#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "mmsystem.h"
static unsigned char source[960];
static int64_t source_length = sizeof(source);
static int prepare_fail = -1, write_fail, reset_fail, close_fail, prepared_count, writes;
static WAVEHDR *headers[4];

const uint8_t *freak_byte_buffer_view(int64_t handle, int64_t *length) {
    *length = source_length;
    return handle == 1 ? source : NULL;
}
UINT waveOutOpen(HWAVEOUT *out, UINT id, const WAVEFORMATEX *fmt,
                 DWORD_PTR cb, DWORD_PTR instance, DWORD flags) {
    assert(id == WAVE_MAPPER && !cb && !instance && flags == CALLBACK_NULL);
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
    puts("WinMM transport mock: queue ownership and failure controls passed");
    return 0;
}
