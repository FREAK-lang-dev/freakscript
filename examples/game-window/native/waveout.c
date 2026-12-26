/*
 * Optional Win32 device transport. All WAV parsing, voice lifetime, resampling,
 * volume, looping and mixing remain in FREAK. No callback enters FREAK.
 * WinMM owns each prepared buffer until WHDR_DONE; application memory is
 * static for process lifetime, including on an unsuccessful device cleanup.
 */
#include <stdint.h>
#include <string.h>
#include <windows.h>
#include <mmsystem.h>
#include "freak_runtime.h"

enum {
    CHANNELS = 2,
    SAMPLE_BYTES = sizeof(int16_t),
    PCM_FRAME_BYTES = CHANNELS * SAMPLE_BYTES,
    QUEUE_SLOTS = 4,
    MAX_BLOCK_FRAMES = 1024,
    MAX_BLOCK_BYTES = MAX_BLOCK_FRAMES * PCM_FRAME_BYTES
};

struct slot {
    WAVEHDR header;
    unsigned char pcm[MAX_BLOCK_BYTES];
    int prepared;
    int submitted;
};

static struct slot slots[QUEUE_SLOTS];
static HWAVEOUT device;
static DWORD block_bytes;
static int queue_depth;
static int failed;
/* Only the optional event-driven probe owns this OS event. No FREAK
   callback runs on the driver's thread. */
static HANDLE completion_event;
static uint64_t submitted_frames;
static uint64_t last_position;

static int refresh(struct slot *s) {
    /* WinMM updates dwFlags asynchronously. The documented polling interface
       requires a fresh read of WHDR_DONE before reusing a submitted buffer. */
    if (s->submitted && (*(volatile DWORD *)&s->header.dwFlags & WHDR_DONE))
        s->submitted = 0;
    return s->prepared && !s->submitted;
}

/* Return 1 on successful close; otherwise keep the handles/static storage
   intact and refuse new writes. Shutdown may wait inside the OS driver. */
int64_t fks_wave_close(void) {
    if (!device) {
        if (completion_event) {
            if (!CloseHandle(completion_event)) return 0;
            completion_event = NULL;
        }
        return 1;
    }
    failed = 1;
    if (waveOutReset(device) != MMSYSERR_NOERROR) return 0;
    int clean = 1;
    for (int i = 0; i < queue_depth; ++i) {
        struct slot *s = &slots[i];
        if (!s->prepared) continue;
        if (!refresh(s) ||
            waveOutUnprepareHeader(device, &s->header, sizeof(s->header)) != MMSYSERR_NOERROR) {
            clean = 0;
            continue;
        }
        s->prepared = 0;
        s->submitted = 0;
    }
    if (!clean || waveOutClose(device) != MMSYSERR_NOERROR) return 0;
    device = NULL;
    failed = 0;
    block_bytes = 0;
    queue_depth = 0;
    submitted_frames = 0;
    last_position = 0;
    if (completion_event) {
        if (!CloseHandle(completion_event)) return 0;
        completion_event = NULL;
    }
    return 1;
}

static int open_profile(int64_t rate, int64_t frame_bytes, int64_t frames,
                        int64_t depth, int event_mode) {
    if (device || completion_event || rate <= 0 || rate > 192000 ||
        frame_bytes != PCM_FRAME_BYTES || frames <= 0 || frames > MAX_BLOCK_FRAMES ||
        depth < 1 || depth > QUEUE_SLOTS)
        return 0;
    WAVEFORMATEX fmt;
    memset(&fmt, 0, sizeof(fmt));
    fmt.wFormatTag = WAVE_FORMAT_PCM;
    fmt.nChannels = CHANNELS;
    fmt.nSamplesPerSec = (DWORD)rate;
    fmt.wBitsPerSample = SAMPLE_BYTES * 8;
    fmt.nBlockAlign = PCM_FRAME_BYTES;
    fmt.nAvgBytesPerSec = fmt.nSamplesPerSec * fmt.nBlockAlign;
    HWAVEOUT opened = NULL;
    if (event_mode) {
        /* Microsoft documents a manual-reset event and ResetEvent before
           each wait; the queue is checked again after resetting. */
        completion_event = CreateEventW(NULL, TRUE, FALSE, NULL);
        if (!completion_event) return 0;
    }
    DWORD callback_mode = event_mode ? CALLBACK_EVENT : CALLBACK_NULL;
    if (waveOutOpen(&opened, WAVE_MAPPER, &fmt, (DWORD_PTR)completion_event,
                    0, callback_mode) != MMSYSERR_NOERROR) {
        fks_wave_close();
        return 0;
    }
    device = opened;
    failed = 0;
    block_bytes = (DWORD)(frames * PCM_FRAME_BYTES);
    queue_depth = (int)depth;
    submitted_frames = 0;
    last_position = 0;
    memset(slots, 0, sizeof(slots));
    for (int i = 0; i < queue_depth; ++i) {
        struct slot *s = &slots[i];
        s->header.lpData = (LPSTR)s->pcm;
        s->header.dwBufferLength = block_bytes;
        if (waveOutPrepareHeader(device, &s->header, sizeof(s->header)) != MMSYSERR_NOERROR) {
            fks_wave_close();
            return 0;
        }
        s->prepared = 1;
    }
    return 1;
}

/* Preserve the original four-slot, nonwaiting GUI path. */
int64_t fks_wave_open(int64_t rate, int64_t frame_bytes, int64_t frames) {
    return open_profile(rate, frame_bytes, frames, QUEUE_SLOTS, 0);
}

/* Opt-in probe profile. The same buffers and ownership rules apply, with a
   configurable queue and a manual-reset OS event for completion wakes. */
int64_t fks_wave_open_event(int64_t rate, int64_t frame_bytes,
                            int64_t frames, int64_t depth) {
    return open_profile(rate, frame_bytes, frames, depth, 1);
}

/* Free buffers, -1 on device/transport failure. Never wait for a free slot. */
int64_t fks_wave_free_slots(void) {
    if (!device || failed) return -1;
    int free_count = 0;
    for (int i = 0; i < queue_depth; ++i) free_count += refresh(&slots[i]);
    return free_count;
}

/* Wait only when the event profile is explicitly chosen. Reset before
   rechecking, preventing a completion between the initial check and reset
   from being lost. A signaled event is a hint, not proof a block is done. */
int64_t fks_wave_wait_more(int64_t previous_free, int64_t timeout_ms) {
    if (!device || failed || !completion_event || timeout_ms < 0 || timeout_ms > 1000 ||
        previous_free < 0 || previous_free >= queue_depth)
        return -1;
    if (fks_wave_free_slots() > previous_free) return 1;
    if (!ResetEvent(completion_event)) return -1;
    if (fks_wave_free_slots() > previous_free) return 1;
    DWORD result = WaitForSingleObject(completion_event, (DWORD)timeout_ms);
    if (result == WAIT_OBJECT_0) return 1;
    if (result == WAIT_TIMEOUT) return 0;
    return -1;
}
int64_t fks_wave_wait(int64_t timeout_ms) {
    return fks_wave_wait_more(0, timeout_ms);
}

/* Device-reported stream cursor, not acoustic latency. TIME_SAMPLES is a
   32-bit per-channel frame count; return -1 for fallback format, regression,
   impossible position or sessions long enough to wrap that counter. */
int64_t fks_wave_played_frames(void) {
    if (!device || failed || submitted_frames > UINT32_MAX) return -1;
    MMTIME time;
    memset(&time, 0, sizeof(time));
    time.wType = TIME_SAMPLES;
    if (waveOutGetPosition(device, &time, sizeof(time)) != MMSYSERR_NOERROR ||
        time.wType != TIME_SAMPLES) return -1;
    uint64_t pos = time.u.sample;
    if (pos > submitted_frames || pos < last_position) return -1;
    last_position = pos;
    return (int64_t)pos;
}

/* 1 = queued, 0 = full, -1 = invalid block or transport failure.
   Copy from the live FREAK ByteBuffer before returning. Driver never keeps
   a FREAK allocation; only the transport's static slot is submitted. */
int64_t fks_wave_submit(int64_t pcm) {
    if (!device || failed) return -1;
    int64_t length = 0;
    const uint8_t *bytes = freak_byte_buffer_view(pcm, &length);
    if (!bytes || length != block_bytes) return -1;
    for (int i = 0; i < queue_depth; ++i) {
        struct slot *s = &slots[i];
        if (!refresh(s)) continue;
        memcpy(s->pcm, bytes, block_bytes);
        if (waveOutWrite(device, &s->header, sizeof(s->header)) != MMSYSERR_NOERROR) {
            failed = 1;
            return -1;
        }
        s->submitted = 1;
        submitted_frames += block_bytes / PCM_FRAME_BYTES;
        return 1;
    }
    return 0;
}
