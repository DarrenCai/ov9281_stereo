# coding=utf-8

import os
import ctypes
from threading import Thread
import sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from uvc.tstc_web_cam import *

import signal
import numpy as np
import cv2
import rclpy
from rclpy.node import Node
from cv_bridge import CvBridge
from sensor_msgs.msg import Image
from std_msgs.msg import Header
from builtin_interfaces.msg import Time

param = (1, 2, 3, 4)

def callback(frame_ptr: ctypes.c_void_p, ptr: ctypes.c_void_p):
    frame = frame_ptr.contents
    if frame.frame_format == UVC_FRAME_FORMAT_MJPEG:
        bytes = memoryview((ctypes.c_char * frame.data_bytes).from_address(frame.data)).tobytes()
        img = correct(cv2.imdecode(np.frombuffer(bytes, dtype=np.uint8), cv2.IMREAD_GRAYSCALE))
        ts = f'{frame.capture_time_finished.tv_sec}.{frame.capture_time_finished.tv_nsec:09d}'
        if img is not None:
            global param
            mono, bridge, pub = param[0], param[1], param[2]
            stamp = Time(sec=frame.capture_time_finished.tv_sec, nanosec=frame.capture_time_finished.tv_nsec)
            x = img.shape[1] // 2
            if mono:
                pub.publish(bridge.cv2_to_imgmsg(img[:,:x], 'mono8', Header(stamp=stamp, frame_id='camera')))
            else:
                pub.publish(bridge.cv2_to_imgmsg(img[:,:x], 'mono8', Header(stamp=stamp, frame_id='left_camera')))
                param[3].publish(bridge.cv2_to_imgmsg(img[:,x:], 'mono8', Header(stamp=stamp, frame_id='right_camera')))
    print(f'{ts} {fourcc(frame.frame_format)}')


def exit(sig: int, frame):
    global streaming
    streaming = False
    rclpy.shutdown()

def publish_stereo_imgs(device_name: str, vs_format: int, width: int, height: int, fps: int, callback, mono: bool = False):
    rclpy.init()
    n = Node('stereo_image')
    if mono:
        pub = n.create_publisher(Image, 'camera', 10)
    else:
        l_pub = n.create_publisher(Image, 'camera/left', 10)
        r_pub = n.create_publisher(Image, 'camera/right', 10)

    bridge = CvBridge()

    ctx = ctypes.POINTER(uvc_context)()
    res = libuvc.uvc_init(ctypes.byref(ctx), None)
    if res < 0:
        return libuvc.uvc_perror(res, 'uvc_init')
        
    print('UVC initialized')

    dev = find_device(ctx, device_name)
    if dev:
        devh = ctypes.POINTER(uvc_device_handle)()
        res = libuvc.uvc_open(dev, ctypes.byref(devh))
        if res == UVC_SUCCESS:
            print('Device opened')

            if find_format(devh, vs_format, width, height, fps):
                fmt = get_frame_format(vs_format)
                print(f'format: {fourcc(fmt)} {width}x{height} {fps}fps')

                ctrl = uvc_stream_ctrl()
                res = libuvc.uvc_get_stream_ctrl_format_size(devh, ctypes.byref(ctrl), fmt, width, height, fps)
                if res == UVC_SUCCESS:
                    file_ptr = libuvc.fopen(ctypes.c_char_p(b'tmp'), ctypes.c_char_p(b'w'))
                    libuvc.uvc_print_stream_ctrl(ctypes.byref(ctrl), file_ptr)
                    file_to_print(file_ptr, 'tmp')

                    global param
                    param = (mono, bridge, pub) if mono else (mono, bridge, l_pub, r_pub)
                    cb = ctypes.CFUNCTYPE(None, ctypes.POINTER(uvc_frame), ctypes.c_void_p)(callback)
                    res = libuvc.uvc_start_streaming(devh, ctypes.byref(ctrl), cb, 12345, 0)
                    if res == UVC_SUCCESS:
                        print('Streaming...')

                        print('Enabling auto exposure ...')
                        res = libuvc.uvc_set_ae_mode(devh, UVC_AUTO_EXPOSURE_MODE_AUTO)
                        if (res == UVC_ERROR_PIPE):
                            print(' ... full AE not supported, trying aperture priority mode')
                            res = libuvc.uvc_set_ae_mode(devh, UVC_AUTO_EXPOSURE_MODE_APERTURE_PRIORITY)
                            if res < 0: libuvc.uvc_perror(res, ' ... uvc_set_ae_mode failed to enable aperture priority mode')
                            else: print(' ... enabled aperture priority auto exposure mode')
                        elif res == UVC_SUCCESS:
                            print(' ... enabled auto exposure')
                        else:
                            libuvc(res, ' ... uvc_set_ae_mode failed to enable auto exposure mode')

                        signal.signal(signal.SIGINT, exit)
                        signal.signal(signal.SIGTSTP, exit)
                        signal.signal(signal.SIGQUIT, exit)
                        signal.signal(signal.SIGTERM, exit)

                        Thread(target = lambda: rclpy.spin(n), daemon = True).start()

                        while streaming:
                            pass

                        libuvc.uvc_stop_streaming(devh)
                        print('Done streaming.')
                    else:
                        libuvc.uvc_perror(res, 'start_streaming')
                else:
                    libuvc.uvc_perror(res, 'get_mode')
            else:
                print('unsupported format: MJPG 2560x800 60fps, available formats:')
                file_ptr = libuvc.fopen(ctypes.c_char_p(b'tmp'), ctypes.c_char_p(b'w'))
                libuvc.uvc_print_diag(devh, file_ptr)
                file_to_print(file_ptr, 'tmp')
            
            libuvc.uvc_close(devh)
            print('Device closed')
        else:
            libuvc.uvc_perror(res, 'uvc_open')
    else:
        libuvc.uvc_perror(UVC_ERROR_NO_DEVICE, 'uvc_find_device')
    
    libuvc.uvc_exit(ctx)
    print('UVC exited')

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('-m', '--mono', help='publish mono image', action='store_true')
    args = parser.parse_args()

    print(f'mono: {args.mono}')
    publish_stereo_imgs('TSTC Web Camera', UVC_VS_FORMAT_MJPEG, 2560, 800, 60, callback, args.mono)