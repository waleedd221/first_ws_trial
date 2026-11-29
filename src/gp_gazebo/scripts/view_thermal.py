#!/usr/bin/env python3
"""ROS 2 16-bit thermal image viewer; click pixels to read approximate degrees C.

Dependencies: python3-opencv, python3-numpy, rclpy, sensor_msgs.
Run after sourcing the ROS 2 and workspace setups.
"""
import argparse
import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image

parser=argparse.ArgumentParser()
parser.add_argument('--topic',default='/thermal/image_raw')
parser.add_argument('--min-c',type=float,default=15.0)
parser.add_argument('--max-c',type=float,default=140.0)
args=parser.parse_args()

class Viewer(Node):
    def __init__(self):
        super().__init__('thermal_inspection_viewer')
        self.frame=None
        self.sub=self.create_subscription(Image,args.topic,self.cb,10)
        self.name='Thermal inspection (click pixel for Celsius; q to exit)'
        cv2.namedWindow(self.name,cv2.WINDOW_NORMAL)
        cv2.setMouseCallback(self.name,self.click)
    def cb(self,m):
        if m.encoding.lower() not in ('mono16','16uc1','16sc1'):
            self.get_logger().warn(f'Expected 16-bit image, got {m.encoding}; configure thermal sensor with L16',throttle_duration_sec=5.0)
            return
        if m.step < m.width*2:return
        data=np.frombuffer(m.data,dtype=('>u2' if m.is_bigendian else '<u2'))
        if len(data) < (m.step//2)*m.height:return
        self.frame=data[:(m.step//2)*m.height].reshape(m.height,m.step//2)[:,:m.width].copy()
    def click(self,event,x,y,flags,userdata):
        x//=8; y//=8
        if event==cv2.EVENT_LBUTTONDOWN and self.frame is not None:
            if 0<=y<self.frame.shape[0] and 0<=x<self.frame.shape[1]:
                # Gazebo thermal L16 uses resolution=0.01 Kelvin per raw unit.
                temp_k=float(self.frame[y,x])*0.01
                print(f'pixel ({x},{y}): {temp_k:.2f} K = {temp_k-273.15:.2f} C')
    def draw(self):
        if self.frame is None:return
        # fixed span keeps colors comparable between inspections
        tc=self.frame.astype(np.float32)*0.01 - 273.15
        scale=np.clip((tc-args.min_c)/(args.max_c-args.min_c)*255,0,255).astype(np.uint8)
        colored=cv2.applyColorMap(scale,cv2.COLORMAP_INFERNO)
        colored=cv2.resize(colored,None,fx=8,fy=8,interpolation=cv2.INTER_NEAREST)
        cv2.putText(colored,f'Range {args.min_c:.0f}..{args.max_c:.0f} C', (5,20),cv2.FONT_HERSHEY_SIMPLEX,.5,(255,255,255),1)
        cv2.imshow(self.name,colored)

rclpy.init()
v=Viewer()
try:
    while rclpy.ok():
        rclpy.spin_once(v,timeout_sec=.05)
        v.draw()
        if cv2.waitKey(1)&0xFF==ord('q'):break
finally:
    v.destroy_node();cv2.destroyAllWindows();rclpy.shutdown()
