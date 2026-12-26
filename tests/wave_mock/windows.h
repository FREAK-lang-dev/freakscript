#ifndef TEST_WINDOWS_H
#define TEST_WINDOWS_H
#include <stdint.h>
#include <stddef.h>
typedef uint32_t DWORD;
typedef char *LPSTR;
typedef uint16_t WORD;
typedef unsigned int UINT;
typedef uintptr_t DWORD_PTR;
typedef void *HWAVEOUT;
typedef void *HANDLE;
typedef int BOOL;
#define TRUE 1
#define FALSE 0
#define WAIT_OBJECT_0 0
#define WAIT_TIMEOUT 258
#define WAIT_FAILED ((DWORD)-1)
HANDLE CreateEventW(void *, BOOL, BOOL, const void *);
BOOL ResetEvent(HANDLE);
BOOL CloseHandle(HANDLE);
DWORD WaitForSingleObject(HANDLE,DWORD);
#endif
