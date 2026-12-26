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
static int failed;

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
    if (!device) return 1;
    failed = 1;
    if (waveOutReset(device) != MMSYSERR_NOERROR) return 0;
    int clean = 1;
    for (int i = 0; i < QUEUE_SLOTS; ++i) {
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
    return 1;
}

int64_t fks_wave_open(int64_t rate, int64_t frame_bytes, int64_t frames) {
    if (device || rate <= 0 || rate > 192000 ||
        frame_bytes != PCM_FRAME_BYTES || frames <= 0 || frames > MAX_BLOCK_FRAMES)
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
    if (waveOutOpen(&opened, WAVE_MAPPER, &fmt, 0, 0, CALLBACK_NULL) != MMSYSERR_NOERROR)
        return 0;
    device = opened;
    failed = 0;
    block_bytes = (DWORD)(frames * PCM_FRAME_BYTES);
    memset(slots, 0, sizeof(slots));
    for (int i = 0; i < QUEUE_SLOTS; ++i) {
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

/* Free buffers, -1 on device/transport failure. Never wait for a free slot. */
int64_t fks_wave_free_slots(void) {
    if (!device || failed) return -1;
    int free_count = 0;
    for (int i = 0; i < QUEUE_SLOTS; ++i) free_count += refresh(&slots[i]);
    return free_count;
}

/* 1 = queued, 0 = full, -1 = invalid block or transport failure.
   Copy from the live FREAK ByteBuffer before returning. Driver never keeps
   a FREAK allocation; only the transport's static slot is submitted. */
int64_t fks_wave_submit(int64_t pcm) {
    if (!device || failed) return -1;
    int64_t length = 0;
    const uint8_t *bytes = freak_byte_buffer_view(pcm, &length);
    if (!bytes || length != block_bytes) return -1;
    for (int i = 0; i < QUEUE_SLOTS; ++i) {
        struct slot *s = &slots[i];
        if (!refresh(s)) continue;
        memcpy(s->pcm, bytes, block_bytes);
        if (waveOutWrite(device, &s->header, sizeof(s->header)) != MMSYSERR_NOERROR) {
            failed = 1;
            return -1;
        }
        s->submitted = 1;
        return 1;
    }
    return 0;
}
