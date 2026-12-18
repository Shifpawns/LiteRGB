#define COBJMACROS
#include <windows.h>
#include <shellapi.h>
#include <taskschd.h>

static const CLSID CLSID_Scheduler = {0x0f87369f, 0xa4e5, 0x4cfc, {0xbd, 0x3e, 0x73, 0xe6, 0x15, 0x45, 0x72, 0xdd}};
static const IID IID_Service = {0x2faba4c7, 0x4da9, 0x4013, {0x96, 0x97, 0x20, 0xcc, 0x3f, 0xd4, 0x0f, 0x85}};

static int run_task(void)
{
    ITaskService *service = NULL;
    ITaskFolder *folder = NULL;
    IRegisteredTask *task = NULL;
    IRunningTask *running = NULL;
    BSTR root = SysAllocString(L"\\");
    BSTR name = SysAllocString(L"LiteRGB");
    VARIANT empty;
    int ok = 0;

    VariantInit(&empty);
    if (SUCCEEDED(CoCreateInstance(&CLSID_Scheduler, NULL, CLSCTX_INPROC_SERVER, &IID_Service, (void **)&service)) &&
        SUCCEEDED(ITaskService_Connect(service, empty, empty, empty, empty)) &&
        SUCCEEDED(ITaskService_GetFolder(service, root, &folder)) &&
        SUCCEEDED(ITaskFolder_GetTask(folder, name, &task)) &&
        SUCCEEDED(IRegisteredTask_Run(task, empty, &running)))
        ok = 1;

    if (running)
        IRunningTask_Release(running);
    if (task)
        IRegisteredTask_Release(task);
    if (folder)
        ITaskFolder_Release(folder);
    if (service)
        ITaskService_Release(service);
    SysFreeString(root);
    SysFreeString(name);
    return ok;
}

static void start_app(LPWSTR *args, int count)
{
    WCHAR params[1024] = L"";
    int i;

    for (i = 2; i < count; i++) {
        if (lstrlenW(params) + lstrlenW(args[i]) + 2 >= 1024)
            break;
        if (i > 2)
            lstrcatW(params, L" ");
        lstrcatW(params, args[i]);
    }
    ShellExecuteW(NULL, NULL, args[1], params, NULL, SW_SHOWNORMAL);
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR line, int show)
{
    int count = 0;
    LPWSTR *args = CommandLineToArgvW(GetCommandLineW(), &count);

    CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);
    if (!run_task() && args && count > 1)
        start_app(args, count);
    CoUninitialize();
    if (args)
        LocalFree(args);
    return 0;
}
