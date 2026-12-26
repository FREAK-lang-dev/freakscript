/* Deterministic FIFO mock for the full FREAK probe entry point. This does
 * not simulate time, a device, latency, or underruns. */
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include "mmsystem.h"

static WAVEHDR *prepared[4], *queued[4];
static int nprepared, nqueued, event_open;
static DWORD position;

HANDLE CreateEventW(void *security, BOOL manual, BOOL initial, const void *name) {
    assert(!security && manual && !initial && !name);
    event_open=1;
    return (HANDLE)2;
}
BOOL ResetEvent(HANDLE event) { assert(event == (HANDLE)2 && event_open); return TRUE; }
BOOL CloseHandle(HANDLE event) { assert(event == (HANDLE)2 && event_open); event_open=0; return TRUE; }
DWORD WaitForSingleObject(HANDLE event, DWORD timeout) {
    assert(event == (HANDLE)2 && event_open && timeout <= 1000);
    if (!nqueued) return WAIT_TIMEOUT;
    WAVEHDR *h=queued[0];
    h->dwFlags=WHDR_PREPARED|WHDR_DONE;
    position+=h->dwBufferLength/4;
    memmove(queued,queued+1,(size_t)(--nqueued)*sizeof(queued[0]));
    return WAIT_OBJECT_0;
}
UINT waveOutOpen(HWAVEOUT *out, UINT id, const WAVEFORMATEX *fmt,
                 DWORD_PTR cb, DWORD_PTR instance, DWORD flags) {
    assert(id==WAVE_MAPPER && cb==(DWORD_PTR)2 && !instance && flags==CALLBACK_EVENT);
    assert(fmt->wFormatTag==WAVE_FORMAT_PCM && fmt->nSamplesPerSec==48000 &&
           fmt->nChannels==2 && fmt->nBlockAlign==4 && fmt->wBitsPerSample==16);
    nprepared=0;nqueued=0;position=0;*out=(void *)1;
    return 0;
}
UINT waveOutPrepareHeader(HWAVEOUT d, WAVEHDR *h, UINT size) {
    assert(d && size==sizeof(*h) && nprepared<4);
    prepared[nprepared++]=h;
    h->dwFlags=WHDR_PREPARED;
    return 0;
}
UINT waveOutWrite(HWAVEOUT d,WAVEHDR *h,UINT size){
    assert(d && size==sizeof(*h) && nqueued<nprepared && !(h->dwFlags&WHDR_INQUEUE));
    h->dwFlags=WHDR_PREPARED|WHDR_INQUEUE; queued[nqueued++]=h; return 0;
}
UINT waveOutGetPosition(HWAVEOUT d,MMTIME *t,UINT size){
    assert(d && size==sizeof(*t) && t->wType==TIME_SAMPLES);
    t->u.sample=position; return 0;
}
UINT waveOutReset(HWAVEOUT d){
    assert(d);for(int i=0;i<nqueued;i++)queued[i]->dwFlags=WHDR_PREPARED|WHDR_DONE;
    nqueued=0;position=0;return 0;
}
UINT waveOutUnprepareHeader(HWAVEOUT d,WAVEHDR *h,UINT size){
    assert(d && size==sizeof(*h) && !(h->dwFlags&WHDR_INQUEUE));h->dwFlags=0;return 0;
}
UINT waveOutClose(HWAVEOUT d){
    assert(d && nqueued==0);for(int i=0;i<nprepared;i++)assert(!prepared[i]->dwFlags);
    return 0;
}
