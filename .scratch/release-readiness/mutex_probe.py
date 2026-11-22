"""一次性互斥探针：运行占用设备期间尝试创建调试会话。

流程：启动 joint 运行 → 等待运行绑定资源并持有租约 → 使用运行实际绑定的
resource_id / project_id / serial 创建调试会话 → 打印响应 → 清理会话（若创建成功）
→ 取消运行收尾。

注意：调试创建接口必须显式绑定项目资源；不要再使用旧版仅传 serial 的请求体。
"""
import json
import time
import urllib.request

BASE = "http://127.0.0.1:8000/api/v1"
HEADERS = {"Content-Type": "application/json", "X-TestDock-Client": "web"}
TID = "02fb058b-7091-48cd-887d-7dd61c725e4f"
APP = "a9feb4f2-9d51-4d6e-9ea1-aeb423901f5f"


def call(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=HEADERS, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode())


status, run = call("POST", "/runs", {
    "task_id": TID, "platform": "android", "application_id": APP,
    "request_key": f"rr-mutex2-{int(time.time())}",
})
print("run:", run.get("display_id"), run.get("id"))
if status >= 300 or not run.get("id"):
    raise SystemExit(f"run create failed: HTTP {status}: {json.dumps(run, ensure_ascii=False)}")

rid = run["id"]

deadline = time.time() + 20
lease_active = False
run_view = run
while time.time() < deadline:
    _, run_view = call("GET", f"/runs/{rid}")
    state = run_view.get("state")
    # 调度器完成资源绑定后，详情同时具备项目、资源 ID 和物理 serial。
    if (
        state in ("dispatching", "running", "finalizing")
        and run_view.get("resource_id")
        and run_view.get("project_id")
        and run_view.get("resource_name")
    ):
        lease_active = True
        break
    if state in ("completed", "errored", "cancelled"):
        break
    time.sleep(0.3)

print(
    "run_state_before_probe:", run_view.get("state"),
    "lease_active:", lease_active,
    "resource:", run_view.get("resource_name"),
)

if lease_active:
    payload = {
        "resource_id": run_view["resource_id"],
        "project_id": run_view["project_id"],
        "serial": run_view["resource_name"],
    }
    st, sess = call("POST", "/debug-sessions", payload)
    print("debug_create ->", st, json.dumps(sess, ensure_ascii=False)[:300])
    if st < 300:
        call("DELETE", f"/debug-sessions/{sess['id']}")
        print("debug session cleaned")
else:
    print("probe skipped: run did not acquire a fully identified resource within 20s")

# 收尾：取消运行，释放设备
st2, cancelled = call("POST", f"/runs/{rid}/cancel", {})
print("cancel ->", st2, json.dumps(cancelled, ensure_ascii=False)[:200])
time.sleep(3)
_, final = call("GET", f"/runs/{rid}")
print("final:", final.get("state"), final.get("outcome"))
