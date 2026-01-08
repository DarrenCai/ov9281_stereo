# coding=utf-8

import os
import ctypes
import sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from uvc.tstc_web_cam import *

folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'frames')
os.makedirs(folder, exist_ok=True)

def callback(frame_ptr: ctypes.c_void_p, ptr: ctypes.c_void_p):
    frame = frame_ptr.contents
    ts = f'{frame.capture_time_finished.tv_sec}.{frame.capture_time_finished.tv_nsec:09d}'
    if frame.frame_format == UVC_FRAME_FORMAT_MJPEG:
        bytes = memoryview((ctypes.c_char * frame.data_bytes).from_address(frame.data)).tobytes()
        img = correct(cv2.imdecode(np.frombuffer(bytes, dtype=np.uint8), cv2.IMREAD_GRAYSCALE))
        if img is not None:
            cv2.imwrite(f'{folder}/{ts}.jpg', img)
    print(f'{ts} {fourcc(frame.frame_format)}')

if __name__ == '__main__':
    start_stream('TSTC Web Camera', UVC_VS_FORMAT_MJPEG, 2560, 800, 60, callback)