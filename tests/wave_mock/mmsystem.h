#ifndef TEST_MMSYSTEM_H
#define TEST_MMSYSTEM_H
#include "windows.h"
typedef struct { WORD wFormatTag, nChannels; DWORD nSamplesPerSec, nAvgBytesPerSec; WORD nBlockAlign, wBitsPerSample, cbSize; } WAVEFORMATEX;
typedef struct { LPSTR lpData; DWORD dwBufferLength, dwBytesRecorded; DWORD_PTR dwUser; DWORD dwFlags, dwLoops; void *lpNext; DWORD_PTR reserved; } WAVEHDR;
enum { WAVE_FORMAT_PCM=1, MMSYSERR_NOERROR=0, CALLBACK_NULL=0, WHDR_DONE=1, WHDR_PREPARED=2, WHDR_INQUEUE=16 };
#define WAVE_MAPPER ((UINT)-1)
UINT waveOutOpen(HWAVEOUT *, UINT, const WAVEFORMATEX *, DWORD_PTR, DWORD_PTR, DWORD);
UINT waveOutPrepareHeader(HWAVEOUT, WAVEHDR *, UINT);
UINT waveOutWrite(HWAVEOUT, WAVEHDR *, UINT);
UINT waveOutReset(HWAVEOUT);
UINT waveOutUnprepareHeader(HWAVEOUT, WAVEHDR *, UINT);
UINT waveOutClose(HWAVEOUT);
#endif
