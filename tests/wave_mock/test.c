#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "mmsystem.h"
static unsigned char source[960];
static int64_t source_length = sizeof(source);
static int prepare_fail = -1, write_fail, reset_fail, close_fail, prepared_count, writes;
static WAVEHDR *headers[4];
static int event_open, event_mode, event_reset_calls, event_wait_calls;
static int complete_on_reset, complete_on_wait, fail_event_close;
static int return_ms, position_error;
static DWORD position;

HANDLE CreateEventW(void *security, BOOL manual, BOOL initial, const void *name) {
    assert(!security && manual && !initial && !name && !event_open);
    event_open=1;
    return (HANDLE)2;
}
BOOL ResetEvent(HANDLE event) {
    assert(event == (HANDLE)2 && event_open);
    ++event_reset_calls;
    if (complete_on_reset) {
        headers[0]->dwFlags = WHDR_PREPARED | WHDR_DONE;
        complete_on_reset = 0;
    }
    return TRUE;
}
BOOL CloseHandle(HANDLE event) {
    assert(event == (HANDLE)2 && event_open);
    if (fail_event_close) return FALSE;
    event_open=0;
    return TRUE;
}
DWORD WaitForSingleObject(HANDLE event, DWORD timeout) {
    assert(event == (HANDLE)2 && event_open && timeout <= 1000);
    ++event_wait_calls;
    if (complete_on_wait) {
        headers[1]->dwFlags = WHDR_PREPARED | WHDR_DONE;
        complete_on_wait = 0;
        return WAIT_OBJECT_0;
    }
    return WAIT_TIMEOUT;
}
UINT waveOutGetPosition(HWAVEOUT d, MMTIME *t, UINT size) {
    assert(d && size==sizeof(*t) && t->wType==TIME_SAMPLES);
    if (position_error) return 1;
    if (return_ms) t->wType=TIME_MS;
    t->u.sample=position;
    return 0;
}

const uint8_t *freak_byte_buffer_view(int64_t handle, int64_t *length) {
    *length = source_length;
    return handle == 1 ? source : NULL;
}
UINT waveOutOpen(HWAVEOUT *out, UINT id, const WAVEFORMATEX *fmt,
                 DWORD_PTR cb, DWORD_PTR instance, DWORD flags) {
    assert(id == WAVE_MAPPER && !instance);
    event_mode = flags == CALLBACK_EVENT;
    if(event_mode) assert(cb == (DWORD_PTR)2 && event_open);
    else assert(!cb && flags == CALLBACK_NULL);
    position = 0;
    assert(fmt->wFormatTag == 1 && fmt->nSamplesPerSec == 48000 &&
           fmt->nChannels == 2 && fmt->wBitsPerSample == 16 &&
           fmt->nBlockAlign == 4 && fmt->nAvgBytesPerSec == 192000);
    *out = (void *)1;
    prepared_count = 0;
    writes = 0;
    memset(headers, 0, sizeof(headers));
    return 0;
}
UINT waveOutPrepareHeader(HWAVEOUT d, WAVEHDR *h, UINT size) {
    assert(d && size == sizeof(*h) && h->dwBufferLength == sizeof(source));
    if (prepared_count == prepare_fail) return 1;
    headers[prepared_count++] = h;
    h->dwFlags = WHDR_PREPARED;
    return 0;
}
UINT waveOutWrite(HWAVEOUT d, WAVEHDR *h, UINT size) {
    assert(d && size == sizeof(*h) && (h->dwFlags & WHDR_PREPARED));
    assert(!(h->dwFlags & WHDR_INQUEUE));
    if (write_fail) return 1;
    ++writes;
    h->dwFlags = WHDR_PREPARED | WHDR_INQUEUE;
    return 0;
}
UINT waveOutReset(HWAVEOUT d) {
    assert(d);
    if (reset_fail) return 1;
    position = 0;
    for (int i=0; i<prepared_count; ++i)
        if (headers[i]) headers[i]->dwFlags = WHDR_PREPARED | WHDR_DONE;
    return 0;
}
UINT waveOutUnprepareHeader(HWAVEOUT d, WAVEHDR *h, UINT size) {
    assert(d && size == sizeof(*h) && !(h->dwFlags & WHDR_INQUEUE));
    h->dwFlags = 0;
    for (int i=0;i<prepared_count;++i) if(headers[i]==h) headers[i]=NULL;
    return 0;
}
UINT waveOutClose(HWAVEOUT d) {
    assert(d);
    for (int i=0;i<prepared_count;++i) assert(!headers[i]);
    return close_fail ? 1 : 0;
}
int64_t fks_wave_open(int64_t,int64_t,int64_t);
int64_t fks_wave_open_event(int64_t,int64_t,int64_t,int64_t);
int64_t fks_wave_wait(int64_t);
int64_t fks_wave_wait_more(int64_t,int64_t);
int64_t fks_wave_played_frames(void);
int64_t fks_wave_close(void);
int64_t fks_wave_free_slots(void);
int64_t fks_wave_submit(int64_t);
int main(void) {
    assert(fks_wave_free_slots() == -1);
    assert(fks_wave_open(48000, 2, 240) == 0);
    assert(fks_wave_open(48000, 4, 240) == 1 && fks_wave_free_slots() == 4);
    memset(source, 0x11, sizeof(source));
    assert(fks_wave_submit(1) == 1 && writes == 1);
    memset(source, 0x22, sizeof(source));
    assert((unsigned char)headers[0]->lpData[0] == 0x11);
    for (int i=0;i<3;i++) assert(fks_wave_submit(1) == 1);
    assert(fks_wave_free_slots() == 0 && fks_wave_submit(1) == 0);
    headers[0]->dwFlags = WHDR_PREPARED | WHDR_DONE;
    assert(fks_wave_free_slots() == 1 && fks_wave_submit(1) == 1);
    assert((unsigned char)headers[0]->lpData[0] == 0x22);
    assert(fks_wave_submit(2) == -1);
    source_length = 959;
    assert(fks_wave_submit(1) == -1);
    source_length = sizeof(source);
    headers[1]->dwFlags = WHDR_PREPARED | WHDR_DONE;
    write_fail = 1;
    assert(fks_wave_submit(1) == -1 && fks_wave_free_slots() == -1);
    reset_fail = 1;
    assert(fks_wave_close() == 0 && fks_wave_open(48000,4,240) == 0);
    reset_fail = 0;
    close_fail = 1;
    assert(fks_wave_close() == 0);
    close_fail = 0;
    assert(fks_wave_close() == 1);
    write_fail = 0;
    prepare_fail = 2;
    assert(fks_wave_open(48000, 4, 240) == 0 && fks_wave_free_slots() == -1);
    prepare_fail = -1;
    assert(fks_wave_open(48000,4,240) == 1 && fks_wave_close() == 1);
    assert(fks_wave_open_event(48000,4,240,5) == 0);
    assert(fks_wave_open_event(48000,4,240,2) == 1 && event_mode && event_open);
    assert(fks_wave_free_slots() == 2);
    assert(fks_wave_wait(10) == 1 && event_reset_calls == 0);
    assert(fks_wave_wait(-1) == -1 && fks_wave_wait(1001) == -1);
    assert(fks_wave_submit(1) == 1 && fks_wave_submit(1) == 1);
    assert(fks_wave_played_frames() == 0);
    position=119; assert(fks_wave_played_frames() == 119);
    position=118; assert(fks_wave_played_frames() == -1);
    position=481; assert(fks_wave_played_frames() == -1);
    position=240; return_ms=1; assert(fks_wave_played_frames() == -1);
    return_ms=0; position_error=1; assert(fks_wave_played_frames() == -1);
    position_error=0; assert(fks_wave_played_frames() == 240);
    /* Completion occurring between initial check and reset must not be lost. */
    complete_on_reset=1;
    assert(fks_wave_wait(10) == 1 && event_reset_calls == 1 && event_wait_calls == 0);
    assert(fks_wave_submit(1) == 1);
    assert(fks_wave_wait(10) == 0 && event_wait_calls == 1);
    complete_on_wait=1;
    assert(fks_wave_wait(10) == 1 && fks_wave_free_slots() == 1);
    assert(fks_wave_wait_more(1, 0) == 0);
    headers[0]->dwFlags = WHDR_PREPARED | WHDR_DONE;
    assert(fks_wave_wait_more(1, 0) == 1 && fks_wave_free_slots() == 2);
    assert(fks_wave_wait_more(2, 0) == -1);
    fail_event_close=1; assert(fks_wave_close() == 0 && event_open);
    assert(fks_wave_open_event(48000,4,240,2) == 0);
    fail_event_close=0; assert(fks_wave_close() == 1 && !event_open);
    puts("WinMM transport mock: queue, event wake race, cursor and failure controls passed");
    return 0;
}
