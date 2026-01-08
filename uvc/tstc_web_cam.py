# coding=utf-8

import os
import ctypes
import signal

import cv2
import numpy as np

libuvc = ctypes.CDLL('libuvc.so')

UVC_SUCCESS = 0
UVC_ERROR_PIPE = -9
UVC_ERROR_NO_DEVICE = -4
UVC_VS_FORMAT_UNCOMPRESSED = 4
UVC_VS_FORMAT_MJPEG = 6
UVC_VS_FORMAT_FRAME_BASED = 16
UVC_FRAME_FORMAT_YUYV = 3
UVC_FRAME_FORMAT_MJPEG = 7
UVC_FRAME_FORMAT_H264 = 8
UVC_AUTO_EXPOSURE_MODE_AUTO = 2
UVC_AUTO_EXPOSURE_MODE_APERTURE_PRIORITY = 8

class uvc_device(ctypes.Structure):
    _fields_ = [
        ('ctx', ctypes.c_void_p),
        ('ref', ctypes.c_int),
        ('usb_dev', ctypes.c_void_p)
    ]

class uvc_device_handle(ctypes.Structure):
    _fields_ = [
        ('dev', ctypes.POINTER(uvc_device)),
        ('prev', ctypes.c_void_p),
        ('next', ctypes.c_void_p),
        ('usb_devh', ctypes.c_void_p),
        ('info', ctypes.c_void_p),
        ('status_xfer', ctypes.c_void_p),
        ('status_buf', ctypes.c_uint8 * 32),
        ('status_cb', ctypes.c_void_p),
        ('status_user_ptr', ctypes.c_void_p),
        ('button_cb', ctypes.c_void_p),
        ('button_user_ptr', ctypes.c_void_p),
        ('streams', ctypes.c_void_p),
        ('is_isight', ctypes.c_uint8),
        ('claimed', ctypes.c_uint32)
    ]

class uvc_context(ctypes.Structure):
    _fields_ = [
        ('usb_ctx', ctypes.c_void_p),
        ('own_usb_ctx', ctypes.c_uint8),
        ('open_devices', ctypes.POINTER(uvc_device_handle)),
        ('handler_thread', ctypes.c_ulong),
        ('kill_handler_thread', ctypes.c_int)
    ]

class uvc_device_descriptor(ctypes.Structure):
     _fields_ = [
        ('idVendor', ctypes.c_uint16),
        ('idProduct', ctypes.c_uint16),
        ('bcdUVC', ctypes.c_uint16),
        ('serialNumber', ctypes.c_char_p),
        ('manufacturer', ctypes.c_char_p),
        ('product', ctypes.c_char_p)
    ]

class uvc_frame_desc(ctypes.Structure):
    _fields_ = [
        ('parent', ctypes.c_void_p),
        ('prev', ctypes.c_void_p),
        ('next', ctypes.c_void_p),
        ('bDescriptorSubtype', ctypes.c_int),
        ('bFrameIndex', ctypes.c_uint8),
        ('bmCapabilities', ctypes.c_uint8),
        ('wWidth', ctypes.c_uint16),
        ('wHeight', ctypes.c_uint16),
        ('dwMinBitRate', ctypes.c_uint32),
        ('dwMaxBitRate', ctypes.c_uint32),
        ('dwMaxVideoFrameBufferSize', ctypes.c_uint32),
        ('dwDefaultFrameInterval', ctypes.c_uint32),
        ('dwMinFrameInterval', ctypes.c_uint32),
        ('dwMaxFrameInterval', ctypes.c_uint32),
        ('dwFrameIntervalStep', ctypes.c_uint32),
        ('bFrameIntervalType', ctypes.c_uint32),
        ('dwBytesPerLine', ctypes.c_uint32),
        ('intervals', ctypes.c_uint32)
    ]

class uvc_format_desc(ctypes.Structure):
    class U(ctypes.Union):
        _fields_ = [
            ('guidFormat', ctypes.c_uint8 * 16),
            ('fourccFormat', ctypes.c_uint8 * 4)
        ]
    class V(ctypes.Union):
        _fields_ = [
            ('bBitsPerPixel', ctypes.c_uint8),
            ('bmFlags', ctypes.c_uint8)
        ]
    _fields_ = [
        ('parent', ctypes.c_void_p),
        ('prev', ctypes.c_void_p),
        ('next', ctypes.c_void_p),
        ('bDescriptorSubtype', ctypes.c_int),
        ('bFormatIndex', ctypes.c_uint8),
        ('bNumFrameDescriptors', ctypes.c_uint8),
        ('u', U),
        ('v', V),
        ('bDefaultFrameIndex', ctypes.c_uint8),
        ('bAspectRatioX', ctypes.c_uint8),
        ('bAspectRatioY', ctypes.c_uint8),
        ('bmInterlaceFlags', ctypes.c_uint8),
        ('bCopyProtect', ctypes.c_uint8),
        ('bVariableSize', ctypes.c_uint8),
        ('frame_descs', ctypes.c_void_p),
        ('still_frame_desc', ctypes.c_void_p)
    ]
    
    @property
    def guidFormat(self):
        return self.u.guidFormat
    
    @guidFormat.setter
    def request_fd(self, value):
        self.u.guidFormat = value
    
    @property
    def fourccFormat(self):
        return self.u.fourccFormat
    
    @fourccFormat.setter
    def request_fd(self, value):
        self.u.fourccFormat = value
    
    @property
    def bBitsPerPixel(self):
        return self.u.bBitsPerPixel
    
    @bBitsPerPixel.setter
    def request_fd(self, value):
        self.u.bBitsPerPixel = value
    
    @property
    def bmFlags(self):
        return self.u.bmFlags
    
    @bmFlags.setter
    def request_fd(self, value):
        self.u.bmFlags = value

class uvc_stream_ctrl(ctypes.Structure):
    _fields_ = [
        ('bmHint', ctypes.c_time_t),
        ('bFormatIndex', ctypes.c_uint8),
        ('bFrameIndex', ctypes.c_uint8),
        ('dwFrameInterval', ctypes.c_uint32),
        ('wKeyFrameRate', ctypes.c_uint16),
        ('wPFrameRate', ctypes.c_uint16),
        ('wCompQuality', ctypes.c_uint16),
        ('wCompWindowSize', ctypes.c_uint16),
        ('wDelay', ctypes.c_uint16),
        ('dwMaxVideoFrameSize', ctypes.c_uint32),
        ('dwMaxPayloadTransferSize', ctypes.c_uint32),
        ('dwClockFrequency', ctypes.c_uint32),
        ('bmFramingInfo', ctypes.c_uint8),
        ('bPreferredVersion', ctypes.c_uint8),
        ('bMinVersion', ctypes.c_uint8),
        ('bMaxVersion', ctypes.c_uint8),
        ('bInterfaceNumber', ctypes.c_uint8)
    ]

class timeval(ctypes.Structure):
    _fields_ = [
        ('tv_sec', ctypes.c_void_p),
        ('tv_usec', ctypes.c_long)
    ]

class timespec(ctypes.Structure):
    _fields_ = [
        ('tv_sec', ctypes.c_void_p),
        ('tv_nsec', ctypes.c_long)
    ]

class uvc_frame(ctypes.Structure):
    _fields_ = [
        ('data', ctypes.c_void_p),
        ('data_bytes', ctypes.c_size_t),
        ('width', ctypes.c_uint32),
        ('height', ctypes.c_uint32),
        ('frame_format', ctypes.c_int),
        ('step', ctypes.c_size_t),
        ('sequence', ctypes.c_uint32),
        ('capture_time', timeval),
        ('capture_time_finished', timespec),
        ('source', ctypes.POINTER(uvc_device_handle)),
        ('library_owns_data', ctypes.c_uint8),
        ('metadata', ctypes.c_void_p),
        ('metadata_bytes', ctypes.c_size_t)
    ]
     
def not_null(ptr):
    try:
        ptr.contents
    except ValueError as e:
        return False
    except Exception:
        pass
    return True

def find_device(ctx: ctypes.c_void_p, device_name: str):
    list = ctypes.pointer(ctypes.POINTER(uvc_device)())
    if libuvc.uvc_get_device_list(ctx, ctypes.byref(list)) != UVC_SUCCESS:
        return None
    
    dev, desc, i, f = ctypes.POINTER(uvc_device)(), ctypes.POINTER(uvc_device_descriptor)(), 0, False
    while f == False and not_null(list[i]):
        if libuvc.uvc_get_device_descriptor(list[i], ctypes.byref(desc)) == UVC_SUCCESS:
            if desc.contents.product.decode().lower() == device_name.lower():
                dev = list[i]
                f = True
        i += 1
    
    return dev if f else None

def find_format(devh: ctypes.c_void_p, vs_format: int, width: int, height: int, fps: int):
    libuvc.uvc_get_format_descs.restype = ctypes.POINTER(uvc_format_desc)
    fmt_desc = libuvc.uvc_get_format_descs(devh)
    while not_null(fmt_desc):
        if fmt_desc.contents.bDescriptorSubtype == vs_format:
            frm_desc = ctypes.cast(fmt_desc.contents.frame_descs, ctypes.POINTER(uvc_frame_desc))
            while not_null(frm_desc):
                if frm_desc.contents.wWidth == width and frm_desc.contents.wHeight == height and \
                    int(10000000 / frm_desc.contents.dwDefaultFrameInterval + .5) == fps:
                    return True
                frm_desc = ctypes.cast(frm_desc.contents.next, ctypes.POINTER(uvc_frame_desc))
        fmt_desc = ctypes.cast(fmt_desc.contents.next, ctypes.POINTER(uvc_format_desc))
    return False

def get_frame_format(vs_format: int):
    if vs_format == UVC_VS_FORMAT_MJPEG:
        return UVC_FRAME_FORMAT_MJPEG
    if vs_format == UVC_VS_FORMAT_FRAME_BASED:
        return UVC_FRAME_FORMAT_H264
    return UVC_FRAME_FORMAT_YUYV

def fourcc(frame_format: int):
    if frame_format == UVC_FRAME_FORMAT_MJPEG:
        return 'MJPG'
    if frame_format == UVC_FRAME_FORMAT_H264:
        return 'H264'
    return 'YUYV'
    
def file_to_print(file_ptr: ctypes.c_void_p, file_path: str):
    libuvc.fflush(file_ptr)
    libuvc.fclose(file_ptr)
    with open('tmp', 'r') as f:
        print(f.read())
    os.remove('tmp')

def correct(img: np.ndarray | None):
    if img is None:
        return None
    x = img.shape[1]//2
    return cv2.hconcat([cv2.rotate(img[:,:x], cv2.ROTATE_180), cv2.rotate(img[:,x:], cv2.ROTATE_180)])

def default_callback(frame_ptr: ctypes.c_void_p, ptr: ctypes.c_void_p):
    frame = frame_ptr.contents
    if frame.frame_format == UVC_FRAME_FORMAT_MJPEG:
        bytes = memoryview((ctypes.c_char * frame.data_bytes).from_address(frame.data)).tobytes()
        cv2.namedWindow('tstc web cam preview', cv2.WINDOW_AUTOSIZE)
        cv2.imshow('tstc web cam preview', correct(cv2.imdecode(np.frombuffer(bytes, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)))
        cv2.waitKey(1)
    print(f'{frame.capture_time_finished.tv_sec}.{frame.capture_time_finished.tv_nsec:09d} {fourcc(frame.frame_format)}')

streaming = True

def default_exit(sig: int, frame):
    global streaming
    streaming = False

def start_stream(device_name: str, vs_format: int, width: int, height: int, fps: int, callback):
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

                        signal.signal(signal.SIGINT, default_exit)
                        signal.signal(signal.SIGTSTP, default_exit)
                        signal.signal(signal.SIGQUIT, default_exit)
                        signal.signal(signal.SIGTERM, default_exit)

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
    # start_stream('TSTC Web Camera', UVC_VS_FORMAT_UNCOMPRESSED, 2560, 800, 5, default_callback)
    start_stream('TSTC Web Camera', UVC_VS_FORMAT_MJPEG, 2560, 800, 60, default_callback)