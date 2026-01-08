# coding=utf-8

import os
import v4l2
import fcntl
import ctypes
import mmap
import subprocess
from copy import deepcopy
import select
import signal
import sys

V4L2_BUF_FLAG_ERROR = 64
buf_type = v4l2.V4L2_BUF_TYPE_VIDEO_CAPTURE
img_width, img_height, pix_fmt = 2560, 800, v4l2.V4L2_PIX_FMT_MJPEG

class FrameData():
    '''
    :timestamp: (secs, usecs)
    :data: bytes of the image
    '''
    def __init__(self, timestamp: v4l2.timeval, data: bytes):
        self.timestamp = timestamp
        self.data = data

def find_device_path():
    p = subprocess.Popen('v4l2-ctl --list-devices', shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    stdout, stderr = p.communicate()
    
    if p.returncode is not None:
        msg = (stderr if p.returncode else stdout).decode()
        for dev_family in msg.split('\n\n'):
            detail = dev_family.split('\n\t')
            if detail[0].startswith('TSTC Web Camera'):
                return detail[1]
    
    return None

def open_device(device_path: str, flags: int = os.O_RDWR | os.O_NONBLOCK):
    fd = os.open(device_path, flags)
    if fd < 0:
        print(f"Failed to open {device_path}")
    return fd

def query_capability(fd: int):
    cap = v4l2.v4l2_capability()
    ret = fcntl.ioctl(fd, v4l2.VIDIOC_QUERYCAP, cap)
    if ret < 0:
        print('Query capability failed')
        return None
    print(f"Driver: {cap.driver.decode()}")
    print(f"capabilities: {cap.capabilities}")
    if cap.capabilities & v4l2.V4L2_CAP_VIDEO_CAPTURE:
        print("Support video capture")
    if cap.capabilities & v4l2.V4L2_CAP_VIDEO_OUTPUT:
        print("Support video output")
    if cap.capabilities & v4l2.V4L2_CAP_VIDEO_OVERLAY:
        print("Support video overlay")
    if cap.capabilities & v4l2.V4L2_CAP_STREAMING:
        print("Support streaming")
    if cap.capabilities & v4l2.V4L2_CAP_READWRITE:
        print("Support read write")
    return cap

def get_buffer_type(cap: v4l2.v4l2_capability) -> int:
    if cap.capabilities & v4l2.V4L2_CAP_VIDEO_CAPTURE:
        return v4l2.V4L2_BUF_TYPE_VIDEO_CAPTURE 
    return 0

def query_input_list(fd: int):
    input, list = v4l2.v4l2_input(), []
    input.index = 0
    try:
        while fcntl.ioctl(fd, v4l2.VIDIOC_ENUMINPUT, input) == 0:
            print(f'input: {input.name}')
            list.append(deepcopy(input))
            input.index += 1
    except OSError as e:
        pass
    return list

def set_input(fd: int, index: int):
    input = v4l2.v4l2_input()
    input.index = index
    ret = fcntl.ioctl(fd, v4l2.VIDIOC_S_INPUT, input)
    if ret < 0:
        print(f'VIDIOC_S_INPUT failed: {ret}')
    return ret

def query_pix_fmt_list(fd: int):
    fmt, list = v4l2.v4l2_fmtdesc(), []
    fmt.type = buf_type
    fmt.index = 0
    try:
        while fcntl.ioctl(fd, v4l2.VIDIOC_ENUM_FMT, fmt) == 0:
            print(f'fmt: {fmt.description}')
            list.append(deepcopy(fmt))
            fmt.index += 1
    except OSError as e:
        pass
    return list

def frm_size_type(type: int) -> str:
    if type == v4l2.V4L2_FRMSIZE_TYPE_DISCRETE:
        return 'discrete'
    elif type == v4l2.V4L2_FRMSIZE_TYPE_CONTINUOUS:
        return 'continuous'
    elif type == v4l2.V4L2_FRMSIZE_TYPE_STEPWISE:
        return 'stepwise'
    return 'unknown'

def query_frm_size_list(fd: int, pixelformat: int):
    frms, list = v4l2.v4l2_frmsizeenum(), []
    frms.pixel_format = pixelformat
    frms.index = 0
    try:
        while fcntl.ioctl(fd, v4l2.VIDIOC_ENUM_FRAMESIZES, frms) == 0:
            list.append(deepcopy(frms))
            frms.index += 1
    except OSError as e:
        pass
    return list

def query_frm_intv(fd: int, width: int, height: int, pixelformat: int):
    fival = v4l2.v4l2_frmivalenum()
    fival.pixel_format = pixelformat
    fival.width = width
    fival.height = height
    if fcntl.ioctl(fd, v4l2.VIDIOC_ENUM_FRAMEINTERVALS, fival) < 0:
        print('VIDIOC_ENUM_FRAMEINTERVALS failed')
        return None
    return fival

def set_pix_fmt(fd: int, width: int, height: int, pixelformat: int):
    fmt = v4l2.v4l2_format()
    fmt.type = buf_type
    fmt.fmt.pix.width = width
    fmt.fmt.pix.height = height
    fmt.fmt.pix.pixelformat = pixelformat
    ret = fcntl.ioctl(fd, v4l2.VIDIOC_S_FMT, fmt)
    if ret < 0:
        print(f'VIDIOC_S_FMT failed: {ret}')
    else:
        actual = v4l2.v4l2_pix_format.from_address(ctypes.addressof(fmt.fmt))
        print(f"pix format {actual.width}x{actual.height}, {actual.pixelformat}")
    return ret

def request_buffers(fd:int, cnt: int):
    reqbufs = v4l2.v4l2_requestbuffers()
    reqbufs.count = cnt
    reqbufs.type = buf_type
    reqbufs.memory = v4l2.V4L2_MEMORY_MMAP
    ret = fcntl.ioctl(fd, v4l2.VIDIOC_REQBUFS, reqbufs)
    if ret < 0:
        print(f'VIDIOC_REQBUFS failed: {ret}')
    return ret

def map_buffer(fd: int, index: int):
    buf = v4l2.v4l2_buffer()
    buf.index = index
    buf.type = buf_type
    buf.memory = v4l2.V4L2_MEMORY_MMAP
    if fcntl.ioctl(fd, v4l2.VIDIOC_QUERYBUF, buf) < 0:
        print("VIDIOC_QUERYBUF failed.")
        return None
    return mmap.mmap(fd, buf.length, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE, offset=buf.m.offset)

def queue_buffer(fd: int, index: int):
    buf = v4l2.v4l2_buffer()
    buf.index = index
    buf.type = buf_type
    buf.memory = v4l2.V4L2_MEMORY_MMAP
    ret = fcntl.ioctl(fd, v4l2.VIDIOC_QBUF, buf)
    if ret < 0:
        print(f'VIDIOC_QBUF failed: {ret}')
    return ret

def init_stereo_stream(device_path: str | None = None):
    if not device_path:
        device_path = find_device_path()
    if not device_path:
        return None

    print(f'device: {find_device_path}')
    # fd = open_device(device_path, os.O_RDWR | os.O_NONBLOCK)
    fd = open_device(device_path, os.O_RDWR)
    if fd < 0:
        return None
    
    cap = query_capability(fd)
    # buf_type = get_buffer_type(cap)
    input_list = query_input_list(fd)
    fmt_list = query_pix_fmt_list(fd)
    for fmt in fmt_list:
        frm_list = query_frm_size_list(fd, fmt.pixelformat)
        for frm_size in frm_list:
            fival = None
            if frm_size.type == v4l2.V4L2_FRMSIZE_TYPE_DISCRETE:
                fival = query_frm_intv(fd, frm_size.discrete.width, frm_size.discrete.height, frm_size.pixel_format)
                if fival:
                    print(f'''{fmt.description} {frm_size.discrete.width}x{frm_size.discrete.height} '''
                          f'''{fival.discrete.denominator}/{fival.discrete.numerator}''')
                else:
                    print(f'{fmt.description} {frm_size.discrete.width}x{frm_size.discrete.height}')
            elif frm_size.type == v4l2.V4L2_FRMSIZE_TYPE_STEPWISE:
                print(f'''{fmt.description} {frm_size.stepwise.min_width}x{frm_size.stepwise.min_height} -> '''
                      f'''{frm_size.stepwise.max_width}x{frm_size.stepwise.max_height} '''
                      f'''step: {frm_size.stepwise.step_width}x{frm_size.stepwise.step_height}''')
            elif frm_size.type == v4l2.V4L2_FRMSIZE_TYPE_CONTINUOUS:
                print(f'{fmt.description} continuous')
            else:
                print(f'{fmt.description} unknown')

    ret = set_pix_fmt(fd, img_width, img_height, pix_fmt)
    ret = request_buffers(fd, 4)
    if ret < 0:
        return None
    
    buffers = []
    for i in range(4):
        buf = map_buffer(fd, i)
        if not buf:
            return None
        buffers.append(buf)
        queue_buffer(fd, i)

    if fcntl.ioctl(fd, v4l2.VIDIOC_STREAMON, ctypes.c_uint(buf_type)) < 0:
        print(f'VIDIOC_STREAMON failed')
        return None

    return fd, buffers

def read_frame(fd: int, buffers):
    poll = select.poll()
    poll.register(fd, select.POLLIN)
    if not poll.poll(2000): # 200ms
        return None
    
    buf = v4l2.v4l2_buffer()
    buf.type = buf_type
    buf.memory = v4l2.V4L2_MEMORY_MMAP

    try:
        fcntl.ioctl(fd, v4l2.VIDIOC_DQBUF, buf)
    except IOError as e:
        print(f'Dequeue error: {e}')
        return None
    
    if buf.flags & V4L2_BUF_FLAG_ERROR:
        print(f'v4l2 buf error! buf flag 0x{buf.flags:x}, index={buf.index}')
        return None
    
    index = buf.index

    if buf.bytesused == 0:
        queue_buffer(fd, index)
        return None
    
    queue_buffer(fd, index)

    return FrameData(buf.timestamp, buffers[index][:buf.bytesused])

def close(fd: int, buffers):
    if fcntl.ioctl(fd, v4l2.VIDIOC_STREAMOFF, ctypes.c_uint(buf_type)) < 0:
        print(f'VIDIOC_STREAMOFF failed')

    for buf in buffers:
        buf.close()

    request_buffers(fd, 0)
    
    os.close(fd)

def exit_wrapper(fd: int, buffers):
    def exit(sig, frame):
        close(fd, buffers)
        sys.exit()

    return exit

if __name__ == '__main__':
    ret = init_stereo_stream()
    if ret:
        fd, buffers = ret
        
        signal.signal(signal.SIGINT, exit_wrapper(fd, buffers))
        signal.signal(signal.SIGTSTP, exit_wrapper(fd, buffers))
        signal.signal(signal.SIGTERM, exit_wrapper(fd, buffers))

        while True:
            frame = read_frame(fd, buffers)
            if frame:
                # with open(f'{frame.timestamp.secs}.{frame.timestamp.usecs:06d}.jpg', 'wb') as f:
                #     f.write(frame.data)
                print(f'{frame.timestamp.secs}.{frame.timestamp.usecs:06d}')
