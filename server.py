# ============================================================
#  R.S. - Red Shirt AI Agent
#  server.py — Flask API (all requests go here)
# ============================================================

from flask import Flask, request, jsonify, send_file, send_from_directory
from flask_cors import CORS
import threading
import os
import sys
import json
import datetime
import time
from collections import deque

import config
import brain
import memory
import voice
import skills
import proactive

from computer_use   import take_screenshot
from mouse_keyboard import human_action
from app_controller import (open_app, close_app, is_app_running,
                            handle_app_command, show_notification,
                            volume_up, volume_down, mute_volume)
from media_player   import (handle_media_command, play_youtube,
                            media_play_pause, media_next, media_previous,
                            system_mute)
from downloader     import handle_download_command, list_downloads
from boot_tasks     import run_full_boot_sequence, add_task, list_tasks

app = Flask(__name__)
CORS(app)

# ── Boot RS ───────────────────────────────────────────────────
version        = memory.calculate_version()
config.VERSION = version
memory.log_system(f"RS server started — v{version}")

# ── Live agent step feed (GUI/mobile polls this) ──────────────
STEPS = deque(maxlen=300)
_step_counter = 0


def _record_step(event):
    """Called by brain.think() for every tool call / result."""
    global _step_counter
    _step_counter += 1
    event = dict(event)
    event["id"]   = _step_counter
    event["time"] = datetime.datetime.now().strftime("%H:%M:%S")
    STEPS.append(event)


# ── Start background services ────────────────────────────────
threading.Thread(target=run_full_boot_sequence, daemon=True).start()
threading.Thread(target=proactive.start_monitor, daemon=True).start()


# ============================================================
#  HELPER — Smart command router (fast paths only)
#  Anything not matched here goes to the AI agent.
# ============================================================

def route_command(cmd, user_input):
    """
    Routes a command to the right module.
    Returns response string or None if not matched (→ AI agent).
    """

    # ── SCREENSHOT ───────────────────────────────────────────
    if cmd in ("screenshot", "take screenshot", "capture screen"):
        path = take_screenshot()
        return f"Screenshot saved to: {path}"

    # ── BOOT TASKS (checked before generic "open"/"add") ─────
    if cmd in ("list tasks", "show tasks"):
        tasks = list_tasks()
        if tasks:
            result = "\n".join([f"• {t['name']} ({t['trigger']})" for t in tasks])
            return f"Scheduled tasks:\n{result}"
        return "No scheduled tasks."

    # ── MEDIA ────────────────────────────────────────────────
    if cmd.startswith("play ") or \
       any(w in cmd for w in ["pause music", "resume music",
                              "next song", "previous song",
                              "open netflix", "open youtube music"]):
        result = handle_media_command(user_input)
        return str(result) if result else "Media command failed."

    # ── DOWNLOADS ────────────────────────────────────────────
    if cmd.startswith("download ") or "list downloads" in cmd:
        result = handle_download_command(user_input)
        if isinstance(result, list):
            return f"Found {len(result)} downloads."
        return "Download started!" if result else "Download failed."

    # ── VOLUME ───────────────────────────────────────────────
    if "volume up"   in cmd: volume_up();   return "Volume increased."
    if "volume down" in cmd: volume_down(); return "Volume decreased."
    if cmd == "mute":        mute_volume(); return "Muted."

    # ── WEBSITE / SEARCH (must come before generic "open ") ──
    if cmd.startswith("open website "):
        return skills.open_website(user_input[13:])
    if cmd.startswith("open url "):
        return skills.open_website(user_input[9:])
    if cmd.startswith("search "):
        return skills.search_web(user_input[7:])
    if cmd.startswith("youtube "):
        return skills.search_youtube(user_input[8:])

    # ── APP CONTROL ──────────────────────────────────────────
    if cmd.startswith("open ") or cmd.startswith("close "):
        target = user_input[5:].strip().lower()

        # Simple "open chrome" / "close spotify" → fast path.
        # Complex multi-intent commands like "open VS Code and play
        # some lofi" must go to the AI agent instead.
        is_simple = (
            len(target.split()) <= 3
            and " and " not in target
            and " then " not in target
            and "," not in target
        )
        if is_simple:
            result = handle_app_command(user_input)
            return (f"Done: {target}." if result
                    else f"I could not {cmd.split()[0]} {target}, sir.")
        return None  # → AI agent handles the multi-intent command

    # ── NOTIFICATION ─────────────────────────────────────────
    if cmd.startswith("notify "):
        msg = user_input[7:].strip()
        show_notification("RS Alert", msg)
        return f"Notification shown: {msg}"

    # ── MOUSE/KEYBOARD ───────────────────────────────────────
    if cmd.startswith("click "):
        parts = cmd.replace("click ", "").split()
        if len(parts) >= 2:
            try:
                x, y = int(parts[0]), int(parts[1])
                human_action("click", x=x, y=y)
                return f"Clicked at ({x}, {y})."
            except ValueError:
                pass

    if cmd.startswith("type "):
        text = user_input[5:]
        human_action("type", text=text)
        return f"Typed: {text}"

    if cmd.startswith("press "):
        key = cmd.replace("press ", "").strip()
        human_action("press", key=key)
        return f"Pressed: {key}"

    # ── REMINDERS (fast path — no AI needed) ─────────────────
    if cmd.startswith("remind ") and " in " in cmd:
        # "remind me in 30 minutes to take a break"
        try:
            after = cmd.split(" in ", 1)[1]
            number = float("".join(c for c in after.split()[0] if c.isdigit()))
            unit   = "".join(c for c in after.split()[0] if c.isalpha()).lower()
            if unit.startswith("h"):
                number *= 60
            message = after.split(" to ", 1)[1] if " to " in after else "Reminder"
            return proactive.add_reminder(message, minutes=number)
        except Exception:
            pass  # fall through to the AI agent

    # ── SIMPLE TIME/DATE ─────────────────────────────────────
    if cmd in ("time", "what time is it"):
        return skills.get_time()
    if cmd in ("date", "what is today"):
        return skills.get_date()

    # ── FILE COMMANDS ────────────────────────────────────────
    if cmd.startswith("create file "):
        return skills.create_file(user_input[12:])
    if cmd.startswith("read file "):
        return skills.read_file(user_input[10:])
    if cmd.startswith("delete file "):
        return skills.delete_file(user_input[12:])
    if cmd.startswith("create folder "):
        return skills.create_folder(user_input[14:])
    if cmd.startswith("delete folder "):
        return skills.delete_folder(user_input[14:])
    if cmd.startswith("list files"):
        parts  = user_input.split(" ", 2)
        folder = parts[2] if len(parts) > 2 else "."
        return skills.list_files(folder)

    # ── EMAIL ────────────────────────────────────────────────
    if cmd.startswith("send email "):
        parts = user_input[11:].split("|")
        if len(parts) >= 3:
            return skills.send_email(parts[0].strip(),
                                     parts[1].strip(),
                                     parts[2].strip())
        return "Format: send email [to] | [subject] | [body]"

    # ── MEMORY ───────────────────────────────────────────────
    if cmd in ("memory", "recall"):
        count  = memory.get_memory_count()
        recent = memory.get_recent_memories(5)
        return f"I have {count} memories.\n{recent}"

    if cmd in ("evolve", "stats", "evolution"):
        return memory.get_evolution_stats()

    if cmd in ("clear", "reset"):
        brain.clear_history()
        return "Session memory cleared."

    # No match — let the AI agent handle it
    return None


# ============================================================
#  ROUTES
# ============================================================

@app.route('/ping', methods=['GET'])
def ping():
    """Health check — used by tunnel, tray and the HUD chip.
    Reports the model that is actually primary: under local_first/local
    that is Ollama, not the cloud fallback.
    """
    policy = config.ENGINE_POLICY
    model  = config.MODEL if policy == "cloud" else config.LOCAL_MODEL
    return jsonify({"status": "online", "version": config.VERSION,
                    "tools": len(brain.TOOLS), "model": model,
                    "policy": policy})


@app.route('/mobile')
def mobile():
    """Serves the mobile control page."""
    return send_file(os.path.join(config.BASE_DIR, 'app', 'mobile.html'))


@app.route('/dashboard')
def dashboard():
    """Serves the web dashboard."""
    return send_file(os.path.join(config.BASE_DIR, 'app', 'index.html'))


# ── Dashboard assets ───────────────────────────────────────
# index.html references "style.css" / "renderer.js" relatively.
# It works from the app/ folder (Electron) but 404s when Flask
# serves it at /dashboard — so serve them explicitly here.
@app.route('/style.css')
def dashboard_css():
    return send_from_directory(os.path.join(config.BASE_DIR, 'app'), 'style.css')


@app.route('/renderer.js')
def dashboard_js():
    return send_from_directory(os.path.join(config.BASE_DIR, 'app'), 'renderer.js')


@app.route('/favicon.ico')
def favicon():
    return send_from_directory(os.path.join(config.BASE_DIR, 'app'), 'icon.ico.ico')


# ── JARVIS HUD (the main interface) ────────────────────────
@app.route('/hud')
def hud():
    """Serves the JARVIS-style holographic interface."""
    return send_file(os.path.join(config.BASE_DIR, 'app', 'hud.html'))


@app.route('/hud.css')
def hud_css():
    return send_from_directory(os.path.join(config.BASE_DIR, 'app'), 'hud.css')


@app.route('/hud.js')
def hud_js():
    return send_from_directory(os.path.join(config.BASE_DIR, 'app'), 'hud.js')


@app.route('/')
def index():
    """Root URL → JARVIS HUD."""
    return send_file(os.path.join(config.BASE_DIR, 'app', 'hud.html'))


# ── Live telemetry (drives the HUD gauges) ─────────────────
@app.route('/telemetry')
def telemetry():
    """Real-time system vitals as JSON."""
    import psutil

    try:
        bat = psutil.sensors_battery()
        battery = bat.percent if bat else None
        charging = bat.power_plugged if bat else None
    except Exception:
        battery = charging = None

    try:
        boot_dt = datetime.datetime.fromtimestamp(psutil.boot_time())
        delta   = datetime.datetime.now() - boot_dt
        days    = delta.days
        hours, rem = divmod(delta.seconds, 3600)
        minutes, _  = divmod(rem, 60)
        uptime = f"{days}d {hours}h {minutes}m" if days else f"{hours}h {minutes}m"
    except Exception:
        uptime = "?"

    # Internet state is maintained by the proactive monitor (no blocking call here)
    online = bool(proactive._last_state.get("internet"))

    return jsonify({
        "cpu":       psutil.cpu_percent(interval=0.2),
        "ram":       psutil.virtual_memory().percent,
        "disk":      psutil.disk_usage("C:\\").percent,
        "battery":   battery,
        "charging":  charging,
        "uptime":    uptime,
        "online":    online,
        "reminders": len(proactive._load_reminders()),
    })


def process_message(user_input, source="user", preset=None):
    """
    Runs one command end-to-end:
      keyword fast-paths → AI agent → speak → record steps.
    Returns the JSON-ready dict used by /chat, /agent/run and the wake word.

    preset=None keeps the classic behaviour (keyword router first, then
    the default-belt agent). Any other preset skips the keyword router —
    "screen" must not be intercepted by open_app, "code_assistant" must
    reach its runner — and dispatches through agents.run().
    """
    memory.log_user(user_input)
    memory.save_pattern(user_input)

    steps_before = _step_counter

    if preset and preset != "chat":
        import agents
        resp_type = "agent"
        try:
            result = agents.run(preset, user_input, on_step=_record_step)
            response = result.get("response", "")
            resp_type = result.get("type", "agent")
        except Exception as e:
            response = f"Preset '{preset}' failed: {type(e).__name__}: {e}"
            resp_type = "error"
        memory.log_rs(response)
    else:
        # Try the fast keyword router first
        cmd       = user_input.lower().strip()
        response  = route_command(cmd, user_input)
        resp_type = "skill"

        # No module handled it — send to the AI agent
        if response is None:
            resp_type = "agent"
            response  = brain.think(user_input, on_step=_record_step)
            memory.log_rs(response)
            memory.save_experience(user_input, response)

    # Speak the response in the background
    if source != "silent":
        threading.Thread(target=voice.speak, args=(response,),
                         daemon=True).start()

    # Collect the agent steps this request produced
    new_steps = [s for s in STEPS if s["id"] > steps_before]

    return {"response": response, "type": resp_type, "steps": new_steps,
            "preset": preset or "chat"}


@app.route('/chat', methods=['POST'])
def chat():
    """
    Main chat endpoint — all commands come here.
    Body: {"message": "...", "source": "user|mobile|hud|boot_task",
           "preset": "chat|simple|code_assistant|..."}   (preset optional)
    Returns: {"response": "...", "type": "agent|skill", "steps": [...]}
    """
    data       = request.json or {}
    user_input = data.get('message', '').strip()
    source     = data.get('source', 'user')
    preset     = (data.get('preset') or '').strip() or None

    if not user_input:
        return jsonify({"error": "Empty message"}), 400

    return jsonify(process_message(user_input, source, preset=preset))


@app.route('/steps', methods=['GET'])
def steps():
    """Live agent step feed. ?since=N returns steps after id N."""
    since = int(request.args.get('since', 0))
    return jsonify({"steps": [s for s in STEPS if s["id"] > since],
                    "last_id": _step_counter})


@app.route('/alerts', methods=['GET'])
def alerts():
    """Proactive alerts feed. ?since=N returns alerts after id N."""
    since = int(request.args.get('since', 0))
    return jsonify({"alerts": proactive.get_alerts(since)})


# ── ALWAYS-ON WAKE WORD ("Hey RS") ─────────────────────────
_wake_state = {"active": False}


def _on_wake_detected():
    """Called from the voice thread when the wake word is heard."""
    def worker():
        command = voice.listen()          # listen once for the real command
        if command in ("timeout", "unclear", "error"):
            return
        memory.log_system(f"Wake word command: {command}")
        process_message(command, source="user")

    threading.Thread(target=worker, daemon=True).start()


@app.route('/wake', methods=['GET', 'POST', 'DELETE'])
def wake():
    """Arm / disarm the always-on 'Hey RS' listener."""
    if request.method == 'GET':
        return jsonify({"active": _wake_state["active"],
                        "word": config.WAKE_WORD})

    if request.method == 'POST':
        started = voice.start_wake_word(on_wake=_on_wake_detected)
        _wake_state["active"] = bool(started)
        memory.log_system("Wake word armed")
        return jsonify({"active": _wake_state["active"],
                        "word": config.WAKE_WORD})

    voice.stop_wake_word()
    _wake_state["active"] = False
    memory.log_system("Wake word disarmed")
    return jsonify({"active": False})


@app.route('/speak', methods=['POST'])
def speak():
    """Make RS speak any text."""
    data = request.json or {}
    text = data.get('text', '')
    voice.speak(text, block=False)
    return jsonify({"status": "speaking"})


@app.route('/screenshot', methods=['GET'])
def screenshot():
    """Take and return a screenshot."""
    path = take_screenshot()
    if path:
        return send_file(path, mimetype='image/png')
    return jsonify({"error": "Screenshot failed"}), 500


@app.route('/stats', methods=['GET'])
def stats():
    """Stats for the UI."""
    count          = memory.get_memory_count()
    version        = memory.calculate_version()
    config.VERSION = version

    feedback_score = 10.0
    if os.path.exists(config.FEEDBACK_PATH):
        with open(config.FEEDBACK_PATH) as f:
            fb = json.load(f)
        if fb:
            good = sum(1 for x in fb if x['rating'] == 'good')
            ok   = sum(1 for x in fb if x['rating'] == 'ok')
            feedback_score = round(((good * 10) + (ok * 6)) / len(fb), 1)

    patterns = []
    if os.path.exists(config.PATTERNS_PATH):
        with open(config.PATTERNS_PATH) as f:
            pdata = json.load(f)
        sorted_p = sorted(pdata.items(), key=lambda x: x[1], reverse=True)[:4]
        patterns = [{"word": w, "count": c} for w, c in sorted_p]

    downloads = list_downloads()

    return jsonify({
        "version":        version,
        "memories":       count,
        "feedback_score": feedback_score,
        "patterns":       patterns,
        "storage_pct":    round(count / config.MAX_MEMORY_ENTRIES * 100, 1),
        "downloads":      len(downloads),
        "tools":          len(brain.TOOLS),
    })


@app.route('/memories', methods=['GET'])
def get_memories():
    """Recent memories."""
    mems = memory.load_memories()
    return jsonify({"memories": mems[-20:]})


@app.route('/feedback', methods=['POST'])
def feedback():
    """Save feedback on an RS response."""
    data   = request.json or {}
    rating = data.get('rating', 'ok')
    user   = data.get('user', '')
    rs     = data.get('rs', '')
    memory.save_feedback(user, rs, rating)
    if rating == 'bad':
        memory.save_improvement_note(f"Bad response to: '{user}'")
    return jsonify({"status": "saved"})


@app.route('/tasks', methods=['GET', 'POST', 'PUT', 'DELETE'])
def tasks():
    """GUI task manager (simple checklist)."""
    if request.method == 'GET':
        if os.path.exists(config.TASKS_PATH):
            with open(config.TASKS_PATH) as f:
                return jsonify({"tasks": json.load(f)})
        return jsonify({"tasks": []})

    if request.method == 'POST':
        task_list = []
        if os.path.exists(config.TASKS_PATH):
            with open(config.TASKS_PATH) as f:
                task_list = json.load(f)
        new_task         = request.json or {}
        new_task['time'] = datetime.datetime.now().strftime("%H:%M")
        task_list.append(new_task)
        with open(config.TASKS_PATH, 'w') as f:
            json.dump(task_list, f)
        return jsonify({"status": "added"})

    if request.method == 'PUT':
        # Persist a checkbox toggle: {"index": n, "done": true/false}
        data = request.json or {}
        idx  = int(data.get('index', -1))
        task_list = []
        if os.path.exists(config.TASKS_PATH):
            with open(config.TASKS_PATH) as f:
                task_list = json.load(f)
        if 0 <= idx < len(task_list):
            task_list[idx]['done'] = bool(data.get('done', False))
            with open(config.TASKS_PATH, 'w') as f:
                json.dump(task_list, f)
            return jsonify({"status": "updated"})
        return jsonify({"status": "invalid index"}), 400

    if request.method == 'DELETE':
        idx = (request.json or {}).get('index', -1)
        if os.path.exists(config.TASKS_PATH):
            with open(config.TASKS_PATH) as f:
                task_list = json.load(f)
            if 0 <= idx < len(task_list):
                task_list.pop(idx)
                with open(config.TASKS_PATH, 'w') as f:
                    json.dump(task_list, f)
        return jsonify({"status": "deleted"})


@app.route('/downloads', methods=['GET'])
def downloads():
    """List all downloads."""
    return jsonify({"downloads": list_downloads()})


@app.route('/scheduled_tasks', methods=['GET'])
def scheduled_tasks():
    """All scheduled boot tasks."""
    from boot_tasks import load_tasks
    return jsonify({"tasks": load_tasks()})


@app.route('/reminders', methods=['GET', 'POST', 'DELETE'])
def reminders():
    """Pending reminders."""
    if request.method == 'POST':
        data = request.json or {}
        return jsonify({"result": proactive.add_reminder(
            data.get("message", "Reminder"),
            minutes=data.get("minutes"),
            at_time=data.get("time"))})
    return jsonify({"reminders": proactive._load_reminders()})


@app.route('/computer', methods=['POST'])
def computer():
    """Direct computer control (used by the mobile app)."""
    data        = request.json or {}
    action_type = data.get('action', '')
    params      = data.get('params', {})
    result      = human_action(action_type, **params)
    return jsonify({"status": "done", "result": str(result)})


# ============================================================
#  OPENJARVIS ROUTES — agents, skills, research, code, traces
# ============================================================

@app.route('/agents', methods=['GET'])
def agents_list():
    """Every preset agent the HUD can switch to."""
    import agents
    return jsonify({"agents": agents.all_presets(),
                    "active": _active_preset["name"]})


@app.route('/agent/run', methods=['POST'])
def agent_run():
    """
    Run one request under a preset agent.
    Body: {"message": "...", "preset": "chat|simple|code_assistant|
           deep_research|morning_digest|monitor|screen", "speak": false}
    Returns: {"response", "type", "preset", "steps", "sources?"}
    """
    data        = request.json or {}
    user_input  = (data.get('message') or '').strip()
    preset_name = data.get('preset') or _active_preset["name"]

    _active_preset["name"] = preset_name

    if not user_input:
        return jsonify({"error": "Empty message"}), 400

    # One code path for every entry point: memory, speaking and the
    # step feed are all handled inside process_message().
    source = "user" if data.get("speak") else "silent"
    return jsonify(process_message(user_input, source, preset=preset_name))


@app.route('/skills', methods=['GET'])
def skills_list():
    """Installed skills + the catalog of known sources."""
    import skills_catalog
    skills_catalog.seed_builtins()
    return jsonify({
        "installed": [{"name": s["name"],
                       "description": s.get("description", ""),
                       "source": s.get("source", "local"),
                       "error": s.get("error"),
                       "tools": [t.get("name") for t in s["tools"]]}
                      for s in skills_catalog.list_installed()],
        "catalog":  skills_catalog.load_catalog(),
        "status":   skills_catalog.status(),
        "tool_count": len(brain.TOOLS),
    })


@app.route('/skills', methods=['POST'])
def skills_install():
    """
    Body: {"action": "install|uninstall|sync", "source": "..."}
    `source` is github:owner/repo, a git/zip URL, a local folder,
    or (for uninstall) the skill name.
    """
    import skills_catalog

    data   = request.json or {}
    action = data.get('action', 'install')
    source = data.get('source', '')

    if action == "sync":
        ok, msg = skills_catalog.sync()
    elif action == "uninstall":
        ok, msg = skills_catalog.uninstall(source)
    elif action == "install":
        if not source:
            return jsonify({"error": "Missing 'source'"}), 400
        ok, msg = skills_catalog.install(source, name=data.get("name"))
    else:
        return jsonify({"error": f"Unknown action '{action}'"}), 400

    changed = brain._load_skill_tools() if ok else "unchanged"
    return jsonify({"ok": ok, "message": msg, "changed": changed,
                    "tool_count": len(brain.TOOLS)}), (200 if ok else 400)


@app.route('/research', methods=['POST'])
def research_run():
    """
    Deep research with citations. Blocking — a full pass takes 20-40s.
    Body: {"question": "...", "depth": 2}
    """
    import research

    data     = request.json or {}
    question = (data.get('question') or '').strip()
    if not question:
        return jsonify({"error": "Empty question"}), 400

    try:
        result = research.research(
            question, depth=int(data.get("depth", 2) or 2),
            on_step=_record_step)
    except Exception as e:
        return jsonify({"error": f"{type(e).__name__}: {e}"}), 500

    return jsonify(result)


@app.route('/code/run', methods=['POST'])
def code_run():
    """
    Sandboxed code execution inside workspace/.
    Body: {"code": "..."} | {"command": "..."} | {"filename": "..."}
    """
    import code_runner

    data = request.json or {}
    try:
        if data.get("code") is not None:
            result = code_runner.run_python(
                data["code"], timeout=int(data.get("timeout", 30) or 30))
        elif data.get("command"):
            result = code_runner.run_shell(
                data["command"], timeout=int(data.get("timeout", 30) or 30))
        elif data.get("filename"):
            result = code_runner.run_python_file(
                data["filename"], timeout=int(data.get("timeout", 30) or 30))
        else:
            return jsonify({"error": "Send 'code', 'command' or 'filename'"}), 400
    except Exception as e:
        return jsonify({"error": f"{type(e).__name__}: {e}"}), 500

    return jsonify({"result": str(result)})


@app.route('/traces', methods=['GET'])
def traces_stats():
    """Trace/learning-loop stats. ?learn=1 also writes improvement notes."""
    import traces

    stats = traces.stats()
    if request.args.get("learn"):
        stats["notes"] = traces.optimize_skills()
    stats["summary"] = traces.summary_line()
    return jsonify(stats)


@app.route('/doctor', methods=['GET'])
def doctor():
    """Health check: engines, search backends, skills, monitor, traces."""
    import engines

    out = {"policy": config.ENGINE_POLICY, "model": ""}

    try:
        out["model"] = engines.get_engine().model
    except Exception:
        pass

    try:
        out["engines"] = engines.doctor()
    except Exception as e:
        out["engines"] = {"error": str(e)}

    try:
        import research
        out["search"] = research.search_backends()
    except Exception as e:
        out["search"] = {"error": str(e)}

    try:
        import skills_catalog
        out["skills"] = skills_catalog.status()
    except Exception as e:
        out["skills"] = str(e)

    try:
        import monitor
        out["monitor"] = monitor.status()
    except Exception as e:
        out["monitor"] = {"error": str(e)}

    try:
        import traces
        out["traces"] = traces.summary_line()
    except Exception as e:
        out["traces"] = str(e)

    return jsonify(out)


@app.route('/digest', methods=['GET', 'POST'])
def digest_route():
    """Build the morning briefing. POST {"speak": false} to skip speech."""
    import digest as digest_mod

    speak = True
    if request.method == 'POST':
        speak = bool((request.json or {}).get("speak", False))

    try:
        result = digest_mod.build_digest(speak=speak, on_step=_record_step)
    except Exception as e:
        return jsonify({"error": f"{type(e).__name__}: {e}"}), 500

    return jsonify(result)


@app.route('/monitor', methods=['GET', 'POST'])
def monitor_route():
    """
    Continuous monitoring agent.
    GET  → status {running, cycles, interval, last_cycle, memory}
    POST → {"action": "start|stop", "interval": 300}
    """
    import monitor

    if request.method == "POST":
        data   = request.json or {}
        action = (data.get("action") or "start").lower()
        if action == "stop":
            msg = monitor.stop()
        else:
            try:
                msg = monitor.start(interval=int(data.get("interval", 300) or 300))
            except Exception as e:
                return jsonify({"error": str(e)}), 500
        memory.log_system(msg)
        return jsonify({"ok": True, "message": msg, "status": monitor.status()})

    return jsonify(monitor.status())


# ============================================================
#  SCHEDULERS — morning digest + monitoring agent
# ============================================================

_active_preset = {"name": "chat"}


def _digest_scheduler():
    """
    Watches the clock and builds the briefing once per day at
    config.BRIEFING_HOUR. Lives in a daemon thread started by main().
    """
    import digest as digest_mod
    fired_on = None

    while True:
        try:
            now = datetime.datetime.now()
            if now.hour == config.BRIEFING_HOUR and now.minute < 10:
                key = now.strftime("%Y-%m-%d")
                if fired_on != key:
                    fired_on = key
                    memory.log_system("Morning digest scheduled — building.")
                    result = digest_mod.build_digest(speak=True)
                    memory.log_rs(result.get("spoken", "")[:400])
        except Exception as e:
            memory.log_system(f"Digest scheduler error: {e}")
        time.sleep(60)


# ============================================================
#  RUN
# ============================================================

def main():
    """
    Server entry point — used by `python server.py` and `rs serve`.
    Refuses to start twice (a forgotten instance would serve OLD code).
    """
    print("=" * 50)
    print(f"  RS Neural Core v{config.VERSION}")
    print(f"  Tools : {len(brain.TOOLS)}")
    print(f"  Memories: {memory.get_memory_count()}")
    print(f"  Server: http://localhost:{config.PORT}")
    print(f"  HUD   : http://localhost:{config.PORT}/hud")
    print(f"  Mobile: http://localhost:{config.PORT}/mobile")
    print("=" * 50)

    # ── Refuse to start twice ──────────────────────────────
    # On Windows, SO_REUSEADDR lets a 2nd process bind the same port,
    # so a forgotten server keeps answering with OLD code (and you get
    # duplicate voice alerts). Test the port first and bail out.
    import socket
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        probe.bind(("0.0.0.0", config.PORT))
    except OSError:
        print(f"  ! Port {config.PORT} is already in use.")
        print("  ! RS server is already running — close it first.")
        return 1
    finally:
        probe.close()

    # ── Background agents ──────────────────────────────────
    # The morning digest fires once a day at BRIEFING_HOUR; the monitor
    # agent takes a snapshot every MONITOR_INTERVAL seconds. Both are
    # daemon threads, so they die with the server.
    threading.Thread(target=_digest_scheduler, daemon=True).start()
    if config.MONITOR_ENABLED:
        import monitor as monitor_mod
        try:
            monitor_mod.start(interval=config.MONITOR_INTERVAL)
            print(f"  ◉ monitor agent: every {config.MONITOR_INTERVAL}s")
        except Exception as e:
            print(f"  ! monitor agent failed: {e}")
    print("  ⏰ digest scheduler: armed")

    app.run(host='0.0.0.0', port=config.PORT, debug=False, threaded=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
