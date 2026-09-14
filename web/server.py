#!/usr/bin/env python3
"""Local FastAPI control plane that reuses the existing registration engine."""
from __future__ import annotations

import collections
import datetime
import threading
import time
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse

import grok_register_ttk as engine

ROOT = Path(__file__).resolve().parent.parent
INDEX_HTML = Path(__file__).resolve().parent / "index.html"
PROXY_POOL_JS = Path(__file__).resolve().parent / "proxy-pool.js"
PROXY_POOL_CSS = Path(__file__).resolve().parent / "proxy-pool.css"
LOGO_JPG = Path(__file__).resolve().parent / "logo-lstudio.jpg"
LOGO_PNG = Path(__file__).resolve().parent / "logo-new-lstudio.png"
LOG_LIMIT = 2000

app = FastAPI(title="grok-register WebUI", version="1.2")

_job_lock = threading.Lock()
_job_thread: Optional[threading.Thread] = None
_controller: Any = None
_maintenance_state: Optional[str] = None
_job_state = {
    "running": False,
    "target": 0,
    "success": 0,
    "fail": 0,
    "pending": 0,
    "warnings": 0,
    "uncertain": 0,
    "cancelled": False,
    "started_at": None,
    "finished_at": None,
    "accounts_file": "",
    "error": "",
}

_log_lock = threading.Lock()
_log_seq = 0
_logs = collections.deque(maxlen=LOG_LIMIT)


def _append_log(message: str) -> None:
    global _log_seq
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), str(message))
    with _log_lock:
        _log_seq += 1
        _logs.append({"seq": _log_seq, "line": line})


def _state_snapshot() -> dict[str, Any]:
    with _job_lock:
        snapshot = dict(_job_state)
        snapshot["maintenance"] = _maintenance_state
        return snapshot


def _begin_maintenance(kind: str) -> None:
    global _maintenance_state
    with _job_lock:
        if _job_state["running"]:
            raise HTTPException(status_code=409, detail="注册任务运行期间不能执行维护操作")
        if _maintenance_state is not None:
            raise HTTPException(
                status_code=409,
                detail="已有维护操作正在执行: %s" % _maintenance_state,
            )
        _maintenance_state = str(kind)


def _end_maintenance(kind: str) -> None:
    global _maintenance_state
    with _job_lock:
        if _maintenance_state == str(kind):
            _maintenance_state = None


def _load_config_if_idle() -> dict[str, Any]:
    with _job_lock:
        if not _job_state["running"] and _maintenance_state is None:
            engine.load_config()
        return dict(engine.config)


def _new_accounts_file() -> str:
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    return str(ROOT / ("accounts_%s.txt" % stamp))


def _update_progress(batch: Any) -> None:
    with _job_lock:
        _job_state["success"] = int(batch.success_count)
        _job_state["fail"] = int(batch.fail_count)
        _job_state["pending"] = int(batch.registered_unsaved_count)
        _job_state["warnings"] = int(batch.postprocess_warning_count)
        _job_state["uncertain"] = int(getattr(batch, "uncertain_count", 0) or 0)
        _job_state["cancelled"] = bool(batch.cancelled)


def _run_job(count: int, controller: Any, accounts_file: str) -> None:
    global _controller
    try:
        batch = engine.run_registration_common(
            count=count,
            log_callback=_append_log,
            cancel_callback=controller.should_stop,
            accounts_output_file=accounts_file,
            observer=lambda batch, _account, _output: _update_progress(batch),
        )
        _update_progress(batch)
    except Exception as exc:
        with _job_lock:
            _job_state["error"] = str(exc)
        _append_log("[!] WebUI 任务异常: %s" % exc)
    finally:
        with _job_lock:
            _job_state["running"] = False
            _job_state["finished_at"] = time.time()
            _job_state["cancelled"] = bool(
                _job_state["cancelled"] or controller.should_stop()
            )
            _controller = None
        _append_log("[*] WebUI 任务结束")


@app.get("/", include_in_schema=False)
def index():
    html = INDEX_HTML.read_text(encoding="utf-8")
    if PROXY_POOL_CSS.is_file():
        html = html.replace("</head>", '<link rel="stylesheet" href="/proxy-pool.css">\n</head>', 1)
    if PROXY_POOL_JS.is_file():
        html = html.replace("</body>", '<script src="/proxy-pool.js"></script>\n</body>', 1)
    return HTMLResponse(html, headers={"Cache-Control": "no-store"})


@app.get("/proxy-pool.js", include_in_schema=False)
def proxy_pool_js():
    return FileResponse(PROXY_POOL_JS, media_type="application/javascript", headers={"Cache-Control": "no-store"})


@app.get("/proxy-pool.css", include_in_schema=False)
def proxy_pool_css():
    return FileResponse(PROXY_POOL_CSS, media_type="text/css", headers={"Cache-Control": "no-store"})


@app.get("/logo-lstudio.jpg", include_in_schema=False)
def logo_lstudio():
    if LOGO_JPG.is_file():
        return FileResponse(LOGO_JPG, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})
    raise HTTPException(status_code=404, detail="Logo not found")


@app.get("/logo-new-lstudio.png", include_in_schema=False)
def logo_new_lstudio():
    if LOGO_PNG.is_file():
        return FileResponse(LOGO_PNG, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})
    raise HTTPException(status_code=404, detail="Logo not found")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/config")
def get_config():
    return {"ok": True, "config": _load_config_if_idle()}


@app.put("/api/config")
async def put_config(request: Request):
    updates = await request.json()
    if not isinstance(updates, dict):
        raise HTTPException(status_code=400, detail="配置更新必须是 JSON 对象")

    allowed = set(engine.DEFAULT_CONFIG)
    unknown = sorted(set(updates) - allowed)
    if unknown:
        raise HTTPException(status_code=400, detail="未知配置项: " + ", ".join(unknown))

    with _job_lock:
        if _job_state["running"]:
            raise HTTPException(status_code=409, detail="任务运行期间不能修改配置")
        if _maintenance_state is not None:
            raise HTTPException(status_code=409, detail="维护操作期间不能修改配置")
        engine.load_config()
        candidate = dict(engine.config)
        candidate.update(updates)
        try:
            validated = engine.validate_config_structure(candidate)
        except engine.ConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        engine.config.clear()
        engine.config.update(validated)
        engine.save_config()
        result = dict(engine.config)
    return {"ok": True, "config": result}


@app.get("/api/proxy-pool/status")
def proxy_pool_status():
    from proxy_pool import manager_snapshot
    cfg = _load_config_if_idle()
    return {"ok": True, **manager_snapshot(config=cfg)}


@app.post("/api/proxy-pool/reload")
def proxy_pool_reload():
    from proxy_pool import get_manager
    kind = "proxy_reload"
    _begin_maintenance(kind)
    try:
        engine.load_config()
        try:
            cfg = engine.validate_config_structure(dict(engine.config))
            manager = get_manager(config=cfg, log=_append_log)
            snapshot = manager.reload_sources(force=True)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        _end_maintenance(kind)
    _append_log("[*] 代理池已重新加载")
    return {"ok": True, **snapshot}


@app.post("/api/proxy-pool/test")
def proxy_pool_test():
    from proxy_pool import get_manager
    kind = "proxy_test"
    _begin_maintenance(kind)
    try:
        engine.load_config()
        try:
            cfg = engine.validate_config_structure(dict(engine.config))
            manager = get_manager(config=cfg, log=_append_log)
            manager.reload_sources(force=True)
            results = manager.probe_all(force=True)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        _end_maintenance(kind)
    _append_log("[*] 代理池测试完成: %s 个节点" % len(results))
    return {"ok": True, "results": results, **manager.snapshot()}


@app.post("/api/proxy-pool/preflight")
def proxy_pool_preflight(node_id: str = Query(..., min_length=1)):
    from proxy_pool import get_manager
    kind = "proxy_preflight"
    _begin_maintenance(kind)
    try:
        engine.load_config()
        try:
            cfg = engine.validate_config_structure(dict(engine.config))
            if not cfg.get("proxy_pool_preflight_enabled", True):
                raise HTTPException(status_code=409, detail="注册路径预检已在配置中关闭")
            manager = get_manager(config=cfg, log=_append_log)
            result = manager.preflight_node(node_id)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        _end_maintenance(kind)
    _append_log("[*] 代理节点注册路径预检完成: %s" % node_id)
    return {"ok": True, "result": result, **manager.snapshot()}


@app.post("/api/proxy-pool/clean")
def proxy_pool_clean():
    from concurrent.futures import ThreadPoolExecutor
    from curl_cffi import requests as cffi_requests
    from proxy_pool import get_manager

    kind = "proxy_clean"
    _begin_maintenance(kind)
    try:
        engine.load_config()
        cfg = engine.config
        proxy_file = cfg.get("proxy_pool_file") or "proxies.txt"
        file_path = ROOT / proxy_file if not Path(proxy_file).is_absolute() else Path(proxy_file)

        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File proxy pool tidak ditemukan: %s" % file_path)

        lines = [line.strip() for line in file_path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
        if not lines:
            raise HTTPException(status_code=400, detail="Daftar proxy kosong")

        _append_log("[*] Memulai pembersihan proxy pool (Total: %s node)..." % len(lines))

        def test_one(p: str):
            host = p.split("@")[1] if "@" in p else p
            try:
                # Test target DuckMail API with 5s timeout
                resp = cffi_requests.get("https://api.duckmail.sbs/domains", proxies={"all": p}, timeout=6)
                if resp.status_code == 200:
                    return p, True, "OK"
                return p, False, "HTTP %s" % resp.status_code
            except Exception as e:
                err = str(e)
                if "402" in err:
                    return p, False, "402 Kuota Habis"
                elif "56" in err or "tunnel" in err.lower():
                    return p, False, "Tunnel Failed"
                return p, False, "Timeout / Conn Error"

        alive = []
        dead_count = 0
        with ThreadPoolExecutor(max_workers=min(12, len(lines))) as executor:
            for p, is_ok, reason in executor.map(test_one, lines):
                host = p.split("@")[1] if "@" in p else p
                if is_ok:
                    alive.append(p)
                    _append_log("[+] Proxy Aktif: %s" % host)
                else:
                    dead_count += 1
                    _append_log("[-] Proxy Dibuang: %s (%s)" % (host, reason))

        if alive:
            file_path.write_text("\n".join(alive) + "\n", encoding="utf-8")
            _append_log("[✓] Pembersihan selesai: %s aktif dipertahankan, %s dibuang." % (len(alive), dead_count))
            # Sinkronkan pembersihan ke database 9Router
            router_db = Path(r"d:\FREELANCE\9router-mibp-version\data\db\data.sqlite")
            if router_db.exists():
                try:
                    import sqlite3, json
                    conn = sqlite3.connect(router_db)
                    cur = conn.cursor()
                    cur.execute("SELECT id, data FROM proxyPools")
                    deleted_from_router = 0
                    alive_set = set(alive)
                    for row_id, raw_data in cur.fetchall():
                        try:
                            d = json.loads(raw_data)
                            p_url = d.get("proxyUrl")
                            if p_url and p_url not in alive_set:
                                cur.execute("DELETE FROM proxyPools WHERE id = ?", (row_id,))
                                deleted_from_router += 1
                        except Exception:
                            pass
                    conn.commit()
                    conn.close()
                    if deleted_from_router > 0:
                        _append_log("[✓] 9Router Database: %s proxy mati otomatis dihapus juga." % deleted_from_router)
                except Exception as db_err:
                    _append_log("[!] Gagal menyinkronkan pembersihan ke 9Router: %s" % db_err)
        else:
            _append_log("[!] PERINGATAN: Semua proxy gagal! proxies.txt dipertahankan agar tidak kosong.")

        # Reload proxy pool manager
        try:
            manager = get_manager(config=cfg, log=_append_log)
            snapshot = manager.reload_sources(force=True)
        except Exception:
            snapshot = {}

        return {
            "ok": True,
            "total_checked": len(lines),
            "alive": len(alive),
            "removed": dead_count,
            "snapshot": snapshot
        }
    finally:
        _end_maintenance(kind)


@app.get("/api/status")
def status():
    return {"ok": True, **_state_snapshot()}


@app.get("/api/logs")
def logs(after: int = Query(default=0, ge=0)):
    with _log_lock:
        entries = [dict(item) for item in _logs if int(item["seq"]) > int(after)]
        latest = int(_log_seq)
    return {"ok": True, "latest": latest, "entries": entries}


@app.post("/api/logs/clear")
def clear_logs():
    global _log_seq
    with _log_lock:
        _logs.clear()
        _log_seq = 0
    return {"ok": True, "cleared": True}



@app.post("/api/start")
def start():
    global _job_thread, _controller

    with _job_lock:
        if _job_state["running"]:
            raise HTTPException(status_code=409, detail="已有注册任务正在运行")
        if _maintenance_state is not None:
            raise HTTPException(status_code=409, detail="维护操作进行中，暂不能启动注册: %s" % _maintenance_state)

        engine.load_config()
        try:
            validated = engine.validate_run_requirements(dict(engine.config))
        except engine.ConfigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        engine.config.clear()
        engine.config.update(validated)

        count = int(engine.config["register_count"])
        controller = engine.CliStopController()
        accounts_file = _new_accounts_file()

        _job_state.update({
            "running": True,
            "target": count,
            "success": 0,
            "fail": 0,
            "pending": 0,
            "warnings": 0,
            "uncertain": 0,
            "cancelled": False,
            "started_at": time.time(),
            "finished_at": None,
            "accounts_file": accounts_file,
            "error": "",
        })
        _controller = controller
        thread = threading.Thread(
            target=_run_job,
            args=(count, controller, accounts_file),
            name="grok-register-web-job",
            daemon=True,
        )
        _job_thread = thread
        try:
            thread.start()
        except Exception:
            _job_state["running"] = False
            _job_state["finished_at"] = time.time()
            _controller = None
            _job_thread = None
            raise

    _append_log("[*] WebUI 启动注册任务，目标数量: %s" % count)
    return {"ok": True, "started": True, "target": count, "accounts_file": accounts_file}


@app.post("/api/stop")
def stop():
    with _job_lock:
        controller = _controller
        running = bool(_job_state["running"])
    if not running or controller is None:
        return {"ok": True, "stopped": False}
    controller.stop()
    _append_log("[!] WebUI 已发送停止请求")
    return {"ok": True, "stopped": True}


@app.get("/api/latest-accounts")
def latest_accounts():
    accounts_files = sorted(ROOT.glob("accounts_*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not accounts_files:
        raise HTTPException(status_code=404, detail="Belum ada file akun yang dihasilkan")
    latest = accounts_files[0]
    return FileResponse(
        latest,
        media_type="text/plain; charset=utf-8",
        filename=latest.name,
        headers={"Cache-Control": "no-store"}
    )



def main() -> None:
    import uvicorn

    uvicorn.run("web.server:app", host="127.0.0.1", port=8092, workers=1)


if __name__ == "__main__":
    main()
