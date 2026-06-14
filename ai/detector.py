import cv2, numpy as np, time, threading, os, queue
from collections import deque
from dataclasses import dataclass, field
from typing import List

try:
    from ultralytics import YOLO
    import torch
    YOLO_OK = True
except ImportError:
    YOLO_OK = False

@dataclass
class DetectionResult:
    count: int = 0
    boxes: List = field(default_factory=list)
    fps: float = 0.0
    confidence_avg: float = 0.0
    timestamp: float = field(default_factory=time.time)
    device: str = "cpu"
    source_type: str = "unknown"

class FrameGrabber:
    def __init__(self, cap):
        self._cap = cap; self._frame = None
        self._lock = threading.Lock(); self._stop = False
        threading.Thread(target=self._loop, daemon=True).start()
    def _loop(self):
        while not self._stop:
            ret, frame = self._cap.read()
            if ret and frame is not None:
                with self._lock:
                    self._frame = frame
    def read(self):
        with self._lock:
            return (True, self._frame.copy()) if self._frame is not None else (False, None)
    def stop(self): self._stop = True

class InferenceWorker:
    def __init__(self, model, device, conf, cls, width, roi):
        self._model=model; self._device=device; self._conf=conf
        self._cls=cls; self._width=width; self._roi=roi
        self._in = queue.Queue(maxsize=1); self._out = queue.Queue(maxsize=2)
        self._stop = False
        threading.Thread(target=self._loop, daemon=True).start()
    def submit(self, frame):
        try:
            try: self._in.get_nowait()
            except queue.Empty: pass
            self._in.put_nowait(frame.copy())
        except queue.Full: pass
    def result(self):
        try: return self._out.get_nowait()
        except queue.Empty: return None
    def _loop(self):
        while not self._stop:
            try: frame = self._in.get(timeout=0.1)
            except queue.Empty: continue
            boxes, conf_avg = self._infer(frame)
            try:
                try: self._out.get_nowait()
                except queue.Empty: pass
                self._out.put_nowait((boxes, conf_avg))
            except queue.Full: pass
    def _infer(self, frame):
        roi_frame, (ox, oy) = self._apply_roi(frame)
        h, w = roi_frame.shape[:2]
        scale = self._width / max(w, 1)
        small = cv2.resize(roi_frame, (self._width, int(h*scale)), interpolation=cv2.INTER_NEAREST) if scale < 1.0 else roi_frame
        if scale >= 1.0: scale = 1.0
        if not self._model: return [], 0.0
        results = self._model(small, verbose=False, classes=[self._cls], conf=self._conf, device=self._device)[0]
        boxes, confs = [], []
        for box in results.boxes:
            conf = float(box.conf[0])
            x1,y1,x2,y2 = map(int, box.xyxy[0])
            boxes.append((int(x1/scale)+ox, int(y1/scale)+oy, int(x2/scale)+ox, int(y2/scale)+oy, conf))
            confs.append(conf)
        return boxes, (sum(confs)/len(confs) if confs else 0.0)
    def _apply_roi(self, frame):
        if self._roi is None: return frame, (0, 0)
        x1,y1,x2,y2 = self._roi
        h,w = frame.shape[:2]
        return frame[max(0,y1):min(h,y2), max(0,x1):min(w,x2)], (max(0,x1), max(0,y1))
    def stop(self): self._stop = True

class PeopleDetector:
    MODEL = "yolov8n.pt"
    CLS   = 0
    def __init__(self, source=0, roi=None, confidence=0.40, display=True,
                 infer_width=320, smooth_win=7, target_fps=30, force_cpu=False, loop_video=True):
        self.source=source; self.roi=roi; self.confidence=confidence
        self.display=display; self.infer_width=infer_width
        self.target_fps=target_fps; self.force_cpu=force_cpu; self.loop_video=loop_video
        self._model=None; self._cap=None; self._grabber=None; self._worker=None
        self._running=False; self._thread=None
        self._latest=DetectionResult(); self._callbacks=[]
        self._count_buf=deque(maxlen=smooth_win); self._last_boxes=[]
        self._device="cpu"

    def load_model(self):
        if not YOLO_OK: print("[AI] No YOLO."); return
        if not self.force_cpu and torch.cuda.is_available():
            self._device = "cuda"; print("[AI] GPU: " + torch.cuda.get_device_name(0))
        else:
            self._device = "cpu"; print("[AI] CPU mode.")
        print("[AI] Loading model...")
        self._model = YOLO(self.MODEL)
        self._model.to(self._device)
        self._model(np.zeros((320,320,3), dtype=np.uint8), verbose=False)
        print("[AI] Ready.")

    def start(self, on_result=None, blocking=False):
        if on_result: self._callbacks.append(on_result)
        if self._model is None: self.load_model()
        self._running = True
        if blocking: self._run()
        else:
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def stop(self):
        self._running = False
        if self._grabber: self._grabber.stop()
        if self._worker: self._worker.stop()
        if self._cap: self._cap.release()
        cv2.destroyAllWindows()

    @property
    def latest(self): return self._latest

    def _run(self):
        if self.source == "mock": self._mock_loop(); return
        is_video = isinstance(self.source, str)
        if is_video and not os.path.isfile(self.source):
            print("[AI] Video not found: " + str(self.source))
            self._mock_loop(); return
        self._detect_loop("video" if is_video else "webcam")

    def _detect_loop(self, stype):
        if stype == "webcam":
            cap = cv2.VideoCapture(self.source, cv2.CAP_DSHOW)
            if not cap.isOpened(): cap = cv2.VideoCapture(self.source)
        else:
            cap = cv2.VideoCapture(self.source)
        if not cap.isOpened(): print("[AI] Cannot open source."); self._mock_loop(); return
        self._cap = cap
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        if stype == "webcam":
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cap.set(cv2.CAP_PROP_FPS, 30)
        self._grabber = FrameGrabber(cap)
        self._worker  = InferenceWorker(self._model, self._device, self.confidence, self.CLS, self.infer_width, self.roi)
        prev = time.time(); interval = 1.0/self.target_fps; ticker = 0
        while self._running:
            t0 = time.time()
            if stype == "webcam":
                ret, frame = self._grabber.read()
            else:
                ret, frame = cap.read()
                if not ret:
                    if self.loop_video: cap.set(cv2.CAP_PROP_POS_FRAMES, 0); continue
                    else: break
            if not ret or frame is None: time.sleep(0.005); continue
            now = time.time(); fps = 1.0/max(now-prev, 1e-6); prev = now
            ticker += 1
            if ticker >= 4:
                ticker = 0; self._worker.submit(frame)
            result = self._worker.result()
            if result is not None:
                boxes, conf_avg = result
                self._last_boxes = boxes
                self._count_buf.append(len(boxes))
                smooth = int(round(sum(self._count_buf)/len(self._count_buf)))
                det = DetectionResult(count=smooth, boxes=boxes, fps=fps, confidence_avg=conf_avg, timestamp=now, device=self._device, source_type=stype)
                self._latest = det
                for cb in self._callbacks: cb(det)
            if self.display:
                vis = self._draw(frame, self._last_boxes, fps, self._latest.count, stype)
                cv2.imshow("Smart Hospital AI (Q=quit)", vis)
                if cv2.waitKey(1) & 0xFF == ord("q"): break
            sl = interval - (time.time()-t0)
            if sl > 0.001: time.sleep(sl)
        self._grabber.stop(); self._worker.stop()
        cap.release(); cv2.destroyAllWindows()

    def _draw(self, frame, boxes, fps, count, stype):
        h, w = frame.shape[:2]
        if w > 800:
            sc = 800/w; frame = cv2.resize(frame, (800,int(h*sc)), interpolation=cv2.INTER_NEAREST)
            boxes = [(int(b[0]*sc),int(b[1]*sc),int(b[2]*sc),int(b[3]*sc),b[4]) for b in boxes]
        out = frame
        if self.roi:
            rx1,ry1,rx2,ry2 = self.roi
            cv2.rectangle(out,(rx1,ry1),(rx2,ry2),(255,200,0),2)
        for (bx1,by1,bx2,by2,conf) in boxes:
            cv2.rectangle(out,(bx1,by1),(bx2,by2),(0,230,80),2)
            cv2.putText(out,"Person "+str(int(conf*100))+"%",(bx1+2,max(by1-5,10)),cv2.FONT_HERSHEY_SIMPLEX,0.4,(0,230,80),1)
        hc = (80,220,80) if count<=2 else (60,190,255) if count<=5 else (40,140,255) if count<=8 else (40,60,255)
        cv2.rectangle(out,(0,0),(420,88),(8,10,22),-1)
        cv2.rectangle(out,(0,0),(420,88),hc,1)
        cv2.putText(out,"Patients: "+str(count),(10,34),cv2.FONT_HERSHEY_DUPLEX,0.9,hc,2)
        delay = 0 if count<=2 else 15 if count<=5 else 30 if count<=8 else 45
        d_str = "No delay" if delay==0 else "+"+str(delay)+" min"
        cv2.putText(out,"Delay:"+d_str+"  FPS:"+str(int(fps))+"  ["+self._device.upper()+"]  "+stype.upper(),(10,66),cv2.FONT_HERSHEY_SIMPLEX,0.42,(160,160,160),1)
        return out

    def _mock_loop(self):
        import random; print("[AI] Mock loop.")
        while self._running:
            count = random.randint(0,12)
            self._latest = DetectionResult(count=count, fps=30.0, timestamp=time.time(), device="cpu", source_type="mock")
            for cb in self._callbacks: cb(self._latest)
            time.sleep(2)
