import argparse, os, sys, time, signal, subprocess, requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()
BACKEND_URL        = os.getenv("BACKEND_URL", "http://localhost:8000")
DETECTION_INTERVAL = int(os.getenv("DETECTION_INTERVAL", 5))
_ROOT              = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path: sys.path.insert(0, _ROOT)

_backend_proc = None
_running      = True

def start_backend():
    global _backend_proc
    print("[MAIN] Starting backend...")
    _backend_proc = subprocess.Popen([sys.executable, "run.py"], cwd=_ROOT)
    for _ in range(20):
        try: requests.get(BACKEND_URL + "/stats", timeout=2); print("[MAIN] Backend ready."); return True
        except: time.sleep(1)
    return False

def push_queue(detected, conf_avg=0.0, source="webcam"):
    try:
        r = requests.put(BACKEND_URL + "/queue/update",
            json={"detected_people": detected, "camera_source": source, "confidence_avg": round(conf_avg, 3)}, timeout=5)
        return r.json()
    except Exception as e:
        print("[MAIN] Push failed: " + str(e)); return {}

def run_detection(source, source_label, force_cpu=False):
    global DETECTION_INTERVAL
    try:
        from ai.detector import PeopleDetector, DetectionResult
        from logic.queue_logic import delay_label
    except ImportError as e:
        print("[MAIN] Import error: " + str(e)); return
    last_push = 0.0
    def on_result(r):
        nonlocal last_push
        now = time.time()
        if now - last_push < DETECTION_INTERVAL: return
        last_push = now
        data = push_queue(r.count, r.confidence_avg, source_label)
        active = data.get("active_patients", r.count)
        print("[" + datetime.now().strftime("%H:%M:%S") + "]  Detected:" + str(r.count).rjust(3) +
              "  Active:" + str(active).rjust(3) + "  " + delay_label(active).ljust(20) +
              "  FPS:" + str(int(r.fps)).rjust(3))
    if source == "mock":
        import random
        while _running:
            c = random.randint(0,12)
            from ai.detector import DetectionResult
            on_result(DetectionResult(count=c, fps=30.0, confidence_avg=0.85))
            time.sleep(DETECTION_INTERVAL)
    else:
        det = PeopleDetector(source=source, display=(source!="mock"),
                             infer_width=320, smooth_win=7, target_fps=30,
                             force_cpu=force_cpu, loop_video=True)
        try: det.start(on_result=on_result, blocking=True)
        except KeyboardInterrupt: det.stop()

def shutdown(sig=None, frame=None):
    global _running
    print("\n[MAIN] Shutting down...")
    _running = False
    if _backend_proc: _backend_proc.terminate()
    sys.exit(0)

signal.signal(signal.SIGINT, shutdown)
signal.signal(signal.SIGTERM, shutdown)

def main():
    global DETECTION_INTERVAL
    p = argparse.ArgumentParser(description="Smart Hospital AI")
    p.add_argument("--video",      action="store_true", help="Use mockvideo/mockvideo.mp4")
    p.add_argument("--file",       type=str, default=None, help="Custom video file path")
    p.add_argument("--mock",       action="store_true", help="Random mock data")
    p.add_argument("--no-backend", action="store_true", help="Skip starting backend")
    p.add_argument("--force-cpu",  action="store_true", help="Force CPU")
    p.add_argument("--interval",   type=int, default=DETECTION_INTERVAL)
    args = p.parse_args()
    DETECTION_INTERVAL = args.interval

    if args.mock:
        source = "mock"; label = "mock"
    elif args.file:
        source = args.file; label = "video_file"
    elif args.video:
        vp = os.path.join(_ROOT, "mockvideo", "mockvideo.mp4")
        source = vp if os.path.isfile(vp) else "mock"
        label  = "mockvideo"
        if source == "mock": print("[MAIN] mockvideo.mp4 not found - using mock data.")
    else:
        source = 0; label = "webcam"

    print("="*55)
    print("  Smart Hospital AI v2")
    print("  Source:    " + str(source))
    print("  Interval:  " + str(DETECTION_INTERVAL) + "s")
    print("  Dashboard: http://localhost:8501")
    print("  API Docs:  " + BACKEND_URL + "/docs")
    print("="*55)

    if not args.no_backend:
        if not start_backend(): sys.exit(1)
        time.sleep(2)

    run_detection(source, label, force_cpu=args.force_cpu)

if __name__ == "__main__":
    main()
