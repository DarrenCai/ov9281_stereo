# coding=utf-8

import os
import ctypes
import sys
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from uvc.tstc_web_cam import *

from tkinter import Tk, Canvas, Button, font
from PIL import Image, ImageTk

from time import perf_counter
import signal

time_trigger = -1
save_mode = 0

canvas, buf1, buf2, curr_buf = None, None, None, None
folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')

def save(stereo_img: np.ndarray, name: str):
    global folder, save_mode, time_trigger
    x = stereo_img.shape[1] // 2
    if save_mode & 1:
        cv2.imwrite(f'{folder}/left/{name}', stereo_img[:,:x])
        print(f'saved left img {name}')
    if save_mode & 2:
        cv2.imwrite(f'{folder}/right/{name}', stereo_img[:,x:])
        print(f'saved right img {name}')
    save_mode = 0
    time_trigger = -1

def callback(frame_ptr: ctypes.c_void_p, ptr: ctypes.c_void_p):
    frame = frame_ptr.contents
    ts = f'{frame.capture_time_finished.tv_sec}.{frame.capture_time_finished.tv_nsec:09d}'
    if frame.frame_format == UVC_FRAME_FORMAT_MJPEG:
        bytes = memoryview((ctypes.c_char * frame.data_bytes).from_address(frame.data)).tobytes()
        img = correct(cv2.imdecode(np.frombuffer(bytes, dtype=np.uint8), cv2.IMREAD_GRAYSCALE))
        if img is not None:
            if save_mode and perf_counter() > time_trigger:
                save(img, f'{ts}.jpg')
            
            global canvas, curr_buf, buf1, buf2
            if curr_buf is buf1:
                buf2 = ImageTk.PhotoImage(Image.fromarray(img))
            else:
                buf1 = ImageTk.PhotoImage(Image.fromarray(img))
            curr_buf = buf2 if curr_buf is buf1 else buf1
            canvas.itemconfig(canvas.img_id, image=curr_buf)

def save_left():
    global time_trigger, save_mode
    time_trigger = perf_counter()
    save_mode = 1

def save_right():
    global time_trigger, save_mode
    time_trigger = perf_counter()
    save_mode = 2

def save_both():
    global time_trigger, save_mode
    time_trigger = perf_counter()
    save_mode = 3

def exit(sig = None, frame = None):
    sys.exit()

def main(device_name: str, vs_format: int, width: int, height: int, fps: int, callback):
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

                os.makedirs(f'{folder}/left', exist_ok=True)
                os.makedirs(f'{folder}/right', exist_ok=True)
                
                root_wd = Tk()
                root_wd.geometry(f'{width}x{height+160}')
                root_wd.title('Collect Camera Images')
                root_wd.minsize(width, height+160)

                global canvas, curr_buf, buf1
                canvas = Canvas(root_wd, width=width, height=height)
                canvas.place(x=0, y=0)
                curr_buf = buf1 = ImageTk.PhotoImage(Image.new('RGB', (width, height), 'white'))
                canvas.img_id = canvas.create_image(width//2, height//2, image=curr_buf)

                font_p = font.Font(size=-50)
                Button(root_wd, text='Save Left', font=font_p, command = save_left).place(x=500, y=height+30)
                Button(root_wd, text='Save Right', font=font_p, command = save_right).place(x=1150, y=height+30)
                Button(root_wd, text='Save Both', font=font_p,command = save_both).place(x=1800, y=height+30)

                root_wd.protocol('WM_DELETE_WINDOW', exit)
                signal.signal(signal.SIGINT, exit)
                signal.signal(signal.SIGTSTP, exit)
                signal.signal(signal.SIGQUIT, exit)
                signal.signal(signal.SIGTERM, exit)

                ctrl = uvc_stream_ctrl()
                res = libuvc.uvc_get_stream_ctrl_format_size(devh, ctypes.byref(ctrl), fmt, width, height, fps)
                if res == UVC_SUCCESS:
                    file_ptr = libuvc.fopen(ctypes.c_char_p(b'tmp'), ctypes.c_char_p(b'w'))
                    libuvc.uvc_print_stream_ctrl(ctypes.byref(ctrl), file_ptr)
                    file_to_print(file_ptr, 'tmp')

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
                        
                        root_wd.mainloop()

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
    main('TSTC Web Camera', UVC_VS_FORMAT_MJPEG, 2560, 800, 60, callback)