#!/usr/bin/env python3
"""打包干净的官方安装源（目录 + zip）、一致性核验，以及封装官方 TUI 的安装器（绝不直接写 installed.json）。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import select
import shutil
import signal
import struct
import sys
import tempfile
import time
import zipfile

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import ui_contract  # noqa: E402
import registration_check  # noqa: E402


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def collect_expected(source_root):
    return registration_check.collect_expected(source_root)


def collect_actual(managed_dir, extra_patterns=None):
    return registration_check.collect_actual(managed_dir, extra_patterns)


def _read_manifest_brief(source_root):
    mf_path = registration_check.find_manifest_path(source_root)
    try:
        m = json.loads(mf_path.read_text(encoding="utf-8"))
        if isinstance(m, dict):
            return str(m.get("name") or "?"), str(m.get("version") or "?")
    except (OSError, ValueError):
        pass
    return "?", "?"


def _print_header(label, source_root, managed_dir=None):
    pid, ver = _read_manifest_brief(source_root)
    extra = " managed=%s" % managed_dir if managed_dir is not None else ""
    print("[%s] source=%s id=%s version=%s%s" % (label, source_root, pid, ver, extra))


def _is_within(child, parent):
    try:
        Path(child).relative_to(Path(parent))
        return True
    except ValueError:
        return False


def validate_build_dir(source_root, build_dir):
    """校验打包/安装暂存输出目录安全（纯路径判断，不做任何文件写入）；不安全抛 ValueError。"""
    src_real = Path(source_root).resolve()
    bd_real = Path(build_dir).resolve()
    if bd_real in (Path("/").resolve(), Path.home().resolve()):
        raise ValueError("build 目录不能为文件系统根目录或用户家目录: %s" % bd_real)
    if _is_within(src_real, bd_real):
        raise ValueError("build 目录不能等于源根或位于源根的祖先层级（否则会搬移源目录）: %s" % bd_real)
    if _is_within(bd_real, src_real) and not _is_within(bd_real, src_real / "build"):
        raise ValueError("源目录内只允许使用 build/ 子目录作为打包输出，禁止指向 scripts/host 等运行目录: %s" % bd_real)
    parts = bd_real.parts
    for i in range(len(parts) - 1):
        if parts[i] == "plugins" and parts[i + 1] == "managed":
            raise ValueError("拒绝把官方 plugins/managed 目录作为打包/暂存输出（会破坏托管副本）: %s" % bd_real)
    return bd_real


def validate_source(source_root):
    source_root = Path(source_root).resolve()
    errors = []
    manifest_path = registration_check.find_manifest_path(source_root)
    if not manifest_path.is_file():
        return ["源目录缺少 kimi.plugin.json（或 .kimi-plugin/plugin.json）"], {}
    text = manifest_path.read_text(encoding="utf-8")
    mfind = ui_contract.check_manifest(text, plugin_root=source_root, check_dir_name=False)
    for f in mfind:
        errors.append("[%s] %s → %s" % (f["rule_id"], f["message"], f["fix"]))
    try:
        manifest = json.loads(text)
    except ValueError:
        return errors or ["kimi.plugin.json JSON 解析失败"], {}

    version = str(manifest.get("version") or "")
    vfile = source_root / "VERSION"
    if vfile.exists():
        vv = vfile.read_text(encoding="utf-8").strip() if vfile.is_file() else ""
        if not vv or vv != version:
            errors.append("VERSION 文件存在但内容 %r 与 manifest version %s 不一致" % (vv, version))
    changelog = source_root / "CHANGELOG.md"
    if changelog.exists():
        if not changelog.is_file():
            errors.append("CHANGELOG.md 不是普通文件")
        else:
            m = re.search(r"^##\s+([^\s]+)", changelog.read_text(encoding="utf-8"), re.M)
            if not m or not ui_contract.SEMVER_RE.match(m.group(1)):
                errors.append("CHANGELOG.md 存在但顶部未找到合法 SemVer 版本标题")
            elif m.group(1) != version:
                errors.append("CHANGELOG 顶部版本 %s 与 manifest version %s 不一致" % (m.group(1), version))

    expected = collect_expected(source_root)
    for rel in sorted(expected):
        if rel.lower().endswith((".js", ".mjs")):
            try:
                jtext = expected[rel].decode("utf-8")
            except UnicodeDecodeError:
                errors.append("[KPK-JS-SYNTAX] %s 不是合法 UTF-8 文本" % rel)
                continue
            for f in ui_contract.check_js_syntax(jtext, path=rel):
                errors.append("[%s] %s: %s → %s" % (f["rule_id"], rel, f["message"], f["fix"]))

    for leak in registration_check.find_secret_leaks(source_root, expected):
        errors.append("[%s] %s → %s" % (leak["rule_id"], leak["message"], leak["fix"]))
    for sym in registration_check.check_package_symlinks(source_root):
        errors.append("[%s] %s → %s" % (sym["rule_id"], sym["message"], sym["fix"]))

    return errors, manifest


def _is_registered(installed_json_path, pid):
    try:
        data = json.loads(Path(installed_json_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    plugins = data.get("plugins") if isinstance(data, dict) else None
    return any(isinstance(p, dict) and p.get("id") == pid for p in (plugins or []))


def run_check(source_root, managed_dir, kimi_home=None):
    _print_header("install-check", source_root, managed_dir)
    errors, manifest = validate_source(source_root)
    if errors:
        for e in errors:
            print("[validate] %s" % e)
        return 1

    kh = registration_check.resolve_kimi_home(kimi_home)
    pid = manifest.get("name")
    if not _is_registered(kh / "plugins" / "installed.json", pid):
        print("[install-check] 插件 %s 未在官方 %s 登记（仅目录存在不算官方安装）" % (pid, kh / "plugins" / "installed.json"))
        return 1

    pats = registration_check.load_kpkignore(source_root)
    m_symlinks = registration_check.find_package_symlinks(managed_dir, extra_patterns=pats)
    if m_symlinks:
        print("[install-check] KPK-PACK-SYMLINK: managed 目录含非忽略符号链接（示例: %s）" % m_symlinks[:5])
        return 1

    missing, extra, changed = registration_check.diff_summary(source_root, managed_dir)
    if missing or extra or changed:
        print("[install-check] 源与官方安装副本不一致 (%s): 缺少=%s 多出=%s 内容不同=%s" % (managed_dir, missing, extra, changed))
        return 1
    n = len(registration_check.collect_expected(source_root))
    print("[install-check] OK: %d 个运行文件与官方安装目录一致且已登记 (version=%s)" % (n, manifest.get("version")))
    return 0


def _list_files_set(d):
    out = set()
    if not Path(d).is_dir():
        return out
    for dirpath, dirnames, filenames in os.walk(str(d)):
        dirnames[:] = [x for x in dirnames if x not in ("__pycache__", ".git")]
        for fn in filenames:
            fp = Path(dirpath) / fn
            if fp.is_symlink() or not fp.is_file():
                continue
            out.add(fp.relative_to(d).as_posix())
    return out - {".DS_Store"}


def _populate_clean_dir(dest, source_root, expected):
    """把 expected 原子写入 dest：旧目录先移旁路，成功后无用户陌生文件则清理旧目录。"""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".kpk-build-", dir=str(dest.parent)))
    moved_old = None
    try:
        for rel, data in expected.items():
            dst = staging / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
            src_file = Path(source_root) / rel
            mode = (src_file.stat().st_mode & 0o777) if src_file.exists() else 0o644
            os.chmod(str(dst), mode)

        if dest.exists():
            moved_old = dest.parent / (dest.name + ".prev-%d-%d" % (int(time.time()), os.getpid()))
            os.rename(str(dest), str(moved_old))
        os.rename(str(staging), str(dest))
    except Exception:
        if moved_old is not None and moved_old.exists() and not dest.exists():
            os.rename(str(moved_old), str(dest))
        raise
    finally:
        if staging.exists():
            shutil.rmtree(str(staging), ignore_errors=True)

    known = set(expected.keys())
    if moved_old is not None and moved_old.exists():
        old_rel = _list_files_set(moved_old)
        if old_rel.issubset(known):
            shutil.rmtree(str(moved_old), ignore_errors=True)
        else:
            print("[install] 旧构建目录含非包内文件，已保留备份以防误删用户数据: %s" % moved_old)

    for sib in sorted(dest.parent.glob(dest.name + ".prev-*")):
        if sib.is_dir() and _list_files_set(sib).issubset(known):
            shutil.rmtree(str(sib), ignore_errors=True)


def run_pack(source_root, build_dir):
    _print_header("install", source_root)
    errors, manifest = validate_source(source_root)
    if errors:
        for e in errors:
            print("[validate] %s" % e)
        return 1

    try:
        build_real = validate_build_dir(source_root, build_dir)
    except ValueError as exc:
        print("[install] %s" % exc, file=sys.stderr)
        return 1

    expected = collect_expected(source_root)
    _populate_clean_dir(build_real, source_root, expected)

    zip_path = build_real.parent / ("%s-%s.zip" % (manifest.get("name"), manifest.get("version")))
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_zip = zip_path.with_suffix(".zip.tmp")
    with zipfile.ZipFile(str(tmp_zip), "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in sorted(expected):
            zf.write(str(build_real / rel), arcname=rel)
    os.replace(str(tmp_zip), str(zip_path))

    print("[install] 干净官方安装源已生成: %s（%d 个文件）" % (build_real, len(expected)))
    print("[install] 可选 zip 安装包: %s" % zip_path)
    print("[install] 一键官方 TUI 安装: python3 %s --source-dir %s --install" % (Path(__file__).resolve(), source_root))
    return 0


def _find_kimi_bin(kimi_home=None):
    env_bin = os.environ.get("KPK_KIMI_BIN")
    if env_bin and Path(env_bin).is_file():
        return str(Path(env_bin))
    kh = registration_check.resolve_kimi_home(kimi_home)
    for cand in (kh / "bin" / "kimi", Path.home() / ".kimi-code" / "bin" / "kimi"):
        if cand.is_file():
            return str(cand)
    which = shutil.which("kimi")
    return which if which else None


def _clean_ansi(s):
    s = re.sub(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)", " ", s)
    s = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", " ", s)
    s = re.sub(r"\x1b.", " ", s)
    return s


def _read_installed_entry(inst_path, pid):
    try:
        data = json.loads(Path(inst_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    plugins = data.get("plugins") if isinstance(data, dict) else None
    for e in plugins or []:
        if isinstance(e, dict) and e.get("id") == pid:
            return e
    return None


def _read_json_version(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError):
        return None


def _managed_manifest_version(managed_root):
    mf = registration_check.find_manifest_path(Path(managed_root))
    return _read_json_version(mf)


def _terminate_pty_child(pid, fd):
    import errno
    if pid and pid > 0:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(pid, sig)
            except OSError:
                try:
                    os.kill(pid, sig)
                except OSError:
                    pass
            waited = 0.0
            while waited < 3.0:
                try:
                    wpid, _ = os.waitpid(pid, os.WNOHANG)
                    if wpid == pid:
                        pid = None
                        break
                except OSError as e:
                    if e.errno == errno.ECHILD:
                        pid = None
                        break
                    break
                time.sleep(0.1)
                waited += 0.1
            if pid is None:
                break
    if fd is not None:
        try:
            os.close(fd)
        except OSError:
            pass


def run_official_install(source_root, kimi_home=None, timeout=180, explicit_build_dir=None):
    source_root = Path(source_root).resolve()
    kh = registration_check.resolve_kimi_home(kimi_home)
    errors, manifest = validate_source(source_root)
    if errors:
        for e in errors:
            print("[validate] %s" % e)
        return 1

    pid_name = str(manifest.get("name") or "")
    expected_version = str(manifest.get("version") or "")
    if not pid_name or not expected_version:
        print("[install] manifest name/version 无效", file=sys.stderr)
        return 1

    if explicit_build_dir:
        try:
            staging_dir = validate_build_dir(source_root, explicit_build_dir)
        except ValueError as exc:
            print("[install] %s" % exc, file=sys.stderr)
            return 1
        if "\r" in str(staging_dir) or "\n" in str(staging_dir):
            print("[install] 安装暂存目录路径含非法换行符: %s" % staging_dir, file=sys.stderr)
            return 1
        _populate_clean_dir(staging_dir, source_root, collect_expected(source_root))
        cleanup_staging = False
    else:
        staging_dir = Path(tempfile.mkdtemp(prefix="kpk-install-"))
        cleanup_staging = True
        expected = collect_expected(source_root)
        for rel, data in expected.items():
            dst = staging_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
            src_file = source_root / rel
            if src_file.exists():
                os.chmod(str(dst), src_file.stat().st_mode & 0o777)

    staging_str = str(staging_dir.resolve())
    if "\r" in staging_str or "\n" in staging_str:
        if cleanup_staging:
            shutil.rmtree(str(staging_dir), ignore_errors=True)
        return 1

    kimi_bin = _find_kimi_bin(kh)
    if not kimi_bin:
        if cleanup_staging:
            shutil.rmtree(str(staging_dir), ignore_errors=True)
        print("[install] 未找到官方 kimi CLI（KPK_KIMI_BIN 可指定路径）；可改用桌面「设置 → 插件 → 自定义」手动安装。", file=sys.stderr)
        return 1

    inst_path = kh / "plugins" / "installed.json"
    before_entry = _read_installed_entry(inst_path, pid_name) or {}
    before_updated = before_entry.get("updatedAt")
    had_before = bool(before_entry)

    workdir = kh / "kpk-tui-workdir"
    try:
        workdir.mkdir(parents=True, exist_ok=True)
        os.chmod(str(workdir), 0o700)
    except OSError as exc:
        if cleanup_staging:
            shutil.rmtree(str(staging_dir), ignore_errors=True)
        print("[install] 无法创建工作区目录 %s: %s" % (workdir, exc), file=sys.stderr)
        return 1

    import fcntl
    import pty
    import termios

    env = dict(os.environ)
    env["KIMI_CODE_HOME"] = str(kh)
    env["TERM"] = "xterm-256color"
    start_ts = time.time()
    deadline = start_ts + max(2.0, float(timeout))
    pid = None
    fd = None
    observed_ok = False
    fail_text = False
    tail_raw = bytearray()
    unread = bytearray()
    post_cmd_raw = bytearray()

    try:
        pid, fd = pty.fork()
        if pid == 0:
            try:
                os.chdir(str(workdir))
                os.execvpe(str(kimi_bin), [str(kimi_bin)], env)
            except Exception:
                os._exit(127)

        os.set_blocking(fd, False)
        try:
            fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 140, 0, 0))
        except OSError:
            pass

        last_out_ts = time.time()
        last_poll_ts = 0.0
        trust_attempts = 0
        last_trust_ts = 0.0
        plugin_attempts = 0
        last_plugin_ts = 0.0
        cmd_sent = False
        banner_seen_ts = None
        progress_msgs = set()
        cmd_text = "/plugins install " + staging_str

        while time.time() < deadline:
            now = time.time()
            child_exited = False
            if pid:
                try:
                    wpid, _ = os.waitpid(pid, os.WNOHANG)
                    if wpid == pid:
                        child_exited = True
                except OSError:
                    child_exited = True

            try:
                rlist, _, _ = select.select([fd], [], [], 0.1)
            except (OSError, ValueError):
                rlist = []
            if rlist:
                while True:
                    try:
                        chunk = os.read(fd, 65536)
                    except BlockingIOError:
                        break
                    except OSError:
                        chunk = b""
                    if not chunk:
                        break
                    tail_raw.extend(chunk)
                    unread.extend(chunk)
                    if len(unread) > 32768:
                        del unread[:len(unread) - 32768]
                    if len(tail_raw) > 32768:
                        del tail_raw[:len(tail_raw) - 32768]
                    if banner_seen_ts is None and (b"Welcome to Kimi Code" in bytes(tail_raw) or b"Send /help" in bytes(tail_raw)):
                        banner_seen_ts = time.time()
                    if cmd_sent:
                        post_cmd_raw.extend(chunk)
                        if len(post_cmd_raw) > 65536:
                            del post_cmd_raw[:len(post_cmd_raw) - 65536]
                    last_out_ts = time.time()

            # 优先看官方 installed.json + managed 版本是否已由官方写入更新
            if now - last_poll_ts >= 0.4:
                last_poll_ts = now
                ent = _read_installed_entry(inst_path, pid_name)
                mver = _managed_manifest_version(kh / "plugins" / "managed" / pid_name)
                if ent is not None and ent.get("updatedAt") != before_updated and mver == expected_version:
                    observed_ok = True
                    print("[install] 已观察到官方 installed.json 与 managed 版本更新，进入安装后只读核验", flush=True)
                    break

            post_cmd_norm = " ".join(_clean_ansi(post_cmd_raw.decode("utf-8", "replace")).split())
            if cmd_sent and ("Install failed" in post_cmd_norm or "Install cancelled" in post_cmd_norm):
                fail_text = True
                break

            if child_exited:
                break

            unread_norm = " ".join(_clean_ansi(bytes(unread).decode("utf-8", "replace")).split())

            if "Trust this folder?" in unread_norm and trust_attempts < 2 and (now - last_trust_ts) >= 1.0:
                if "ws_trust" not in progress_msgs:
                    progress_msgs.add("ws_trust")
                    print("[install] 处理 TUI 工作区信任提示（默认光标已在 Trust this folder，直接回车）", flush=True)
                unread.clear()
                os.write(fd, b"\r")
                trust_attempts += 1
                last_trust_ts = now
                last_out_ts = time.time()
                time.sleep(0.3)
                continue

            if (
                cmd_sent
                and "Trust and install" in unread_norm
                and "Trust this folder?" not in unread_norm
                and plugin_attempts < 2
                and (now - last_plugin_ts) >= 1.5
            ):
                if "plug_trust" not in progress_msgs:
                    progress_msgs.add("plug_trust")
                    print("[install] 处理第三方插件确认框（从默认 Exit 下移选择 Trust and install）", flush=True)
                unread.clear()
                os.write(fd, b"\x1b[B")
                time.sleep(0.2)
                os.write(fd, b"\r")
                plugin_attempts += 1
                last_plugin_ts = time.time()
                last_out_ts = last_plugin_ts
                time.sleep(0.3)
                continue

            ready_for_cmd = (banner_seen_ts is not None and (now - banner_seen_ts) >= 0.5) or (now - start_ts) >= 8.0
            if (
                not cmd_sent
                and ready_for_cmd
                and "Trust this folder?" not in unread_norm
                and "Trust and install" not in unread_norm
            ):
                print("[install] 发送官方 TUI 命令: %s" % cmd_text, flush=True)
                unread.clear()
                payload = cmd_text.encode("utf-8")
                for i in range(0, len(payload), 32):
                    os.write(fd, payload[i:i + 32])
                    time.sleep(0.01)
                time.sleep(0.15)
                os.write(fd, b"\r")
                cmd_sent = True
                last_out_ts = time.time()
    finally:
        _terminate_pty_child(pid, fd)
        if cleanup_staging:
            shutil.rmtree(str(staging_dir), ignore_errors=True)

    if fail_text or not observed_ok:
        tail_show = _clean_ansi(tail_raw.decode("utf-8", "replace"))
        tail_show = " ".join(tail_show.split())[-1500:]
        print("[install] 官方 TUI 安装未完成（%s）。尾部输出: %s" % ("安装失败或被取消" if fail_text else "超时或未确认官方记录更新", tail_show), file=sys.stderr)
        return 1

    findings = registration_check.check_official_registration(source_root, kh, check_entry_payload=False)
    entry_after = _read_installed_entry(inst_path, pid_name)
    post_problems = []
    if entry_after is None:
        post_problems.append("安装后 installed.json 未找到插件记录")
    else:
        en = entry_after.get("enabled")
        if not isinstance(en, bool):
            post_problems.append("安装后 enabled 非布尔值")
        if had_before and "enabled" in before_entry and en != before_entry.get("enabled"):
            post_problems.append("enabled 开关未保留原选择（原=%s 现=%s）" % (before_entry.get("enabled"), en))
        exp_managed = (kh / "plugins" / "managed" / pid_name).resolve()
        raw_root = entry_after.get("root")
        got_root = Path(raw_root).expanduser().resolve() if isinstance(raw_root, str) and raw_root else None
        if got_root != exp_managed:
            post_problems.append("安装后 root=%r 非官方托管目录 %s" % (raw_root, exp_managed))
        mver_after = _managed_manifest_version(exp_managed)
        if mver_after != expected_version:
            post_problems.append("managed manifest 版本=%r 与预期 %s 不一致" % (mver_after, expected_version))

    for f in findings:
        post_problems.append("[%s] %s" % (f["rule_id"], f["message"]))

    if post_problems:
        for p in post_problems:
            print("[install] 后置核验失败: %s" % p, file=sys.stderr)
        return 1

    en_after = entry_after.get("enabled")
    print("[install] OK: %s 已官方安装到 managed (version=%s, enabled=%s, root=%s)" % (
        pid_name, expected_version, en_after, entry_after.get("root")
    ))
    print("[install] 若含 DOM loader 且引导标签已更新，请用户在方便时按一次 Cmd+R 刷新桌面宿主页面；官方 Hook/MCP/Skill 按客户端规则热重载。")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="kimi-plugin-kit 官方插件打包与安装一致性检查（不改 installed.json）")
    parser.add_argument("--source-dir", help="源插件包根目录（默认当前工作目录或 KPK_SOURCE_DIR）")
    parser.add_argument("--build-dir", help="干净打包输出目录（普通打包默认 <源>/build/install-src；--install 默认用临时目录）")
    parser.add_argument("--managed-dir", help="官方 managed 安装目录（默认 <kimi_home>/plugins/managed/<id> 或 KPK_MANAGED_DIR）")
    parser.add_argument("--check", action="store_true", help="只校验源文件集与官方 managed 一致且已官方注册，不写入任何文件")
    parser.add_argument("--check-registered", action="store_true", help="校验已官方注册且受官方开关与托管约束（含 entryPayload 核验）")
    parser.add_argument("--install", action="store_true", help="打包干净临时源并驱动官方 kimi TUI /plugins install 自动安装与核验")
    parser.add_argument("--install-timeout", type=float, default=180.0, help="--install 官方 TUI 等待超时秒数（默认 180）")
    parser.add_argument("--kimi-home", help="KIMI_CODE_HOME 根目录（默认 KIMI_CODE_HOME 环境变量或 ~/.kimi-code）")
    parser.add_argument("--desktop-dist", help="entryPayload 核验用 desktop-dist 目录覆盖")
    args = parser.parse_args(argv)

    if sum(1 for x in (args.check, args.check_registered, args.install) if x) > 1:
        print("错误：--check、--check-registered、--install 互斥，只能选一个", file=sys.stderr)
        return 2

    source_root = Path(
        args.source_dir or os.environ.get("KPK_SOURCE_DIR") or str(Path.cwd())
    ).resolve()
    kh = registration_check.resolve_kimi_home(args.kimi_home)
    default_id = _read_manifest_brief(source_root)[0]
    if default_id == "?":
        default_id = "unknown-plugin"

    if args.install:
        timeout = args.install_timeout if args.install_timeout and args.install_timeout > 0 else 180.0
        return run_official_install(source_root, kh, timeout=timeout, explicit_build_dir=args.build_dir)

    managed_dir = Path(
        args.managed_dir
        or os.environ.get("KPK_MANAGED_DIR")
        or str(kh / "plugins" / "managed" / default_id)
    ).resolve()

    if args.check_registered:
        _print_header("registered-check", source_root, managed_dir)
        findings = registration_check.check_official_registration(
            source_root, args.kimi_home, check_entry_payload=True, desktop_dist=args.desktop_dist
        )
        if findings:
            for i, f in enumerate(findings, 1):
                print("%d. [%s] %s" % (i, f["rule_id"], f["message"]))
                print("   修法: %s" % f["fix"])
            return 1
        print("[registered-check] OK: %s 已官方注册在 managed 且文件集与约束正常" % default_id)
        return 0
    if args.check:
        return run_check(source_root, managed_dir, args.kimi_home)

    build_dir = Path(
        args.build_dir or os.environ.get("KPK_BUILD_DIR") or str(source_root / "build" / "install-src")
    ).resolve()
    return run_pack(source_root, build_dir)


if __name__ == "__main__":
    sys.exit(main())
