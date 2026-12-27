"""
SmartVoyage 一键启动脚本（Windows / PyCharm 均可使用）

启动顺序：
    1. MCP 工具服务：mcp_ticket_server / mcp_weather_server / mcp_trip_server
    2. A2A 子代理：weather_server / ticket_server / trip_server
    3. Web API：api_server

用法：
    cd SmartVoyage
    python start_all.py

停止：
    按 Ctrl+C，脚本会统一关闭全部 7 个进程。

前置条件：MySQL、Milvus 已启动，数据库已初始化，.env 或环境变量已配置。
"""
import os
import signal
import socket
import subprocess
import sys
import threading
import time

from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))
ROOT_DIR = os.path.dirname(BASE_DIR)          # 仓库上级目录，保证 from SmartVoyage.* 可导入
PYTHON = sys.executable
STARTUP_TIMEOUT = 90                          # 每组服务的启动等待上限（秒）


class Service:
    def __init__(self, name, script, port, group):
        self.name = name
        self.script = script
        self.port = port
        self.group = group


SERVICES = [
    Service("mcp_ticket",  "mcp_server/mcp_ticket_server.py",  8001, "MCP 工具服务"),
    Service("mcp_weather", "mcp_server/mcp_weather_server.py", 8002, "MCP 工具服务"),
    Service("mcp_trip",    "mcp_server/mcp_trip_server.py",    8003, "MCP 工具服务"),
    Service("weather_agent", "a2a_server/weather_server.py",   5005, "A2A 子代理"),
    Service("ticket_agent",  "a2a_server/ticket_server.py",    5006, "A2A 子代理"),
    Service("trip_agent",    "a2a_server/trip_server.py",      5007, "A2A 子代理"),
    Service("api_server",  "api_server.py",                    8080, "Web API"),
]

GROUPS = ["MCP 工具服务", "A2A 子代理", "Web API"]

_print_lock = threading.Lock()


def port_open(port, host="127.0.0.1", timeout=0.3):
    """检测本地端口是否已被监听。"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex((host, port)) == 0


def build_env():
    env = os.environ.copy()
    # SmartVoyage 目录（from config / from create_logger）和
    # 仓库上级目录（from SmartVoyage.config）都需要在导入路径中
    paths = [BASE_DIR, ROOT_DIR]
    if env.get("PYTHONPATH"):
        paths.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(paths)
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def stream_output(name, proc):
    """把子进程输出加上名称前缀，实时转发到当前控制台。"""
    prefix = f"[{name}] "
    for line in proc.stdout:
        with _print_lock:
            sys.stdout.write(prefix + line)
            sys.stdout.flush()


def launch(service, env):
    kwargs = dict(
        cwd=BASE_DIR,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    if os.name == "nt":
        # 单独进程组，方便统一发送 Ctrl+Break 优雅退出
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP

    proc = subprocess.Popen([PYTHON, service.script], **kwargs)
    threading.Thread(
        target=stream_output, args=(service.name, proc), daemon=True
    ).start()
    return proc


def wait_until_ready(running, group):
    """等待该组服务端口全部就绪；任一进程提前退出则报错。"""
    pending = [(svc, proc) for svc, proc in running if svc.group == group]
    deadline = time.time() + STARTUP_TIMEOUT

    while pending:
        for svc, proc in list(pending):
            code = proc.poll()
            if code is not None:
                raise RuntimeError(
                    f"{svc.name} 启动失败并已退出（退出码 {code}）"
                )
            if port_open(svc.port):
                print(f"  [OK] {svc.name} 已就绪：http://127.0.0.1:{svc.port}")
                pending.remove((svc, proc))
        if pending and time.time() > deadline:
            names = ", ".join(svc.name for svc, _ in pending)
            raise TimeoutError(f"等待服务启动超时：{names}")
        if pending:
            time.sleep(0.3)


def stop_process(proc):
    """优先优雅退出，超时后强制结束。"""
    if proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            proc.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            proc.terminate()
        proc.wait(timeout=5)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def stop_all(running):
    if not running:
        return
    print("\n正在停止全部服务...")
    for _, proc in running:
        stop_process(proc)
    print("全部服务已停止。")


def main():
    print("=" * 60)
    print("SmartVoyage 一键启动")
    print("=" * 60)

    if not os.environ.get("DASHSCOPE_API_KEY"):
        print("提示：未检测到环境变量 DASHSCOPE_API_KEY，大模型调用可能失败。")

    # 先检查端口，避免重复启动或端口冲突
    occupied = [svc for svc in SERVICES if port_open(svc.port)]
    if occupied:
        print("以下端口已被占用，请先关闭对应服务：")
        for svc in occupied:
            print(f"  - {svc.name}: {svc.port}")
        return 1

    env = build_env()
    running = []
    exit_code = 0
    try:
        for group in GROUPS:
            print(f"\n>>> 启动 {group} ...")
            for svc in SERVICES:
                if svc.group == group:
                    proc = launch(svc, env)
                    running.append((svc, proc))
                    print(f"  [启动] {svc.name} (PID {proc.pid})")
            wait_until_ready(running, group)

        print("\n" + "=" * 60)
        print("全部 7 个服务已启动：")
        print("  Web 页面：http://127.0.0.1:8080")
        print("  API 文档：http://127.0.0.1:8080/docs")
        print("按 Ctrl+C 停止全部服务")
        print("=" * 60)

        while True:
            for svc, proc in running:
                code = proc.poll()
                if code is not None:
                    raise RuntimeError(
                        f"{svc.name} 已意外退出（退出码 {code}），正在关闭其余服务"
                    )
            time.sleep(1)

    except KeyboardInterrupt:
        print("\n收到 Ctrl+C，准备退出...")
    except Exception as exc:
        print(f"\n启动/运行失败：{exc}")
        exit_code = 1
    finally:
        stop_all(running)

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
