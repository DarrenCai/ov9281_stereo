# coding=utf-8

import os
import sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from uvc.tstc_web_cam import *

if __name__ == '__main__':
    start_stream('TSTC Web Camera', UVC_VS_FORMAT_MJPEG, 2560, 800, 60, default_callback)