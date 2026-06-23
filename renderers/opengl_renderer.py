"""
AR-рендерер с поддержкой 2D-текста и 3D-объектов.
Куб для перерабатываемого пластика, треугольник для неперерабатываемого.
"""

import cv2
import glfw
from OpenGL.GL import *
from OpenGL.GLU import *
import numpy as np
import time
from framework.core import IRenderer

class OpenGLRenderer(IRenderer):
    """
    Рендерер для AR: 
    - Куб для RECYCLABLE пластика
    - Треугольник для NON-RECYCLABLE пластика
    """
    
    def __init__(self, width: int = 1024, height: int = 768, 
                 show_fps: bool = True, show_recommendation: bool = True):
        self.width = width
        self.height = height
        self.show_fps = show_fps
        self.show_recommendation = show_recommendation
        self.window = None
        self.texture_id = None
        self.rotation_angle = 0  # угол вращения
        self.last_time = time.time()
        self._init_opengl()
    
    def _init_opengl(self):
        if not glfw.init():
            raise RuntimeError("Failed to initialize GLFW")
        
        glfw.window_hint(glfw.RESIZABLE, glfw.TRUE)
        self.window = glfw.create_window(self.width, self.height, "AR Framework - Plastic Recognition", None, None)
        if not self.window:
            glfw.terminate()
            raise RuntimeError("Failed to create GLFW window")
        
        glfw.make_context_current(self.window)
        glfw.swap_interval(1)

        self.width, self.height = glfw.get_framebuffer_size(self.window)
        glViewport(0, 0, self.width, self.height)
        
        glEnable(GL_DEPTH_TEST)
        glEnable(GL_TEXTURE_2D)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glClearColor(0.0, 0.0, 0.0, 1.0)

        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        gluPerspective(45, self.width / self.height, 0.1, 100.0)
        glMatrixMode(GL_MODELVIEW)

        self.texture_id = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, self.texture_id)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
    
    def _update_texture(self, frame):
        """Загружает кадр в текстуру OpenGL."""
        h, w = frame.shape[:2]
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        glBindTexture(GL_TEXTURE_2D, self.texture_id)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, w, h, 0, GL_RGB, GL_UNSIGNED_BYTE, frame_rgb)
    
    def _draw_background(self):
        """Рисует видеокадр на весь экран как фон."""
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        glOrtho(0, self.width, 0, self.height, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()
        
        glDisable(GL_DEPTH_TEST)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.texture_id)
        
        glColor3f(1, 1, 1)
        glBegin(GL_QUADS)
        glTexCoord2f(0, 1); glVertex2f(0, 0)
        glTexCoord2f(1, 1); glVertex2f(self.width, 0)
        glTexCoord2f(1, 0); glVertex2f(self.width, self.height)
        glTexCoord2f(0, 0); glVertex2f(0, self.height)
        glEnd()
        
        glDisable(GL_TEXTURE_2D)
        glEnable(GL_DEPTH_TEST)
        
        glPopMatrix()
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
    
    def _draw_rotating_cube(self):
        """Рисует вращающийся 3D-куб в 2 раза меньшего размера."""
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        gluPerspective(45, self.width / self.height, 0.1, 100.0)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()
        
        # Позиционируем камеру
        gluLookAt(0, 0, 5, 0, 0, 0, 0, 1, 0)
        
        # Вращение и позиция (справа снизу, размер уменьшен вдвое)
        glRotatef(self.rotation_angle, 1, 1, 0)
        glTranslatef(1.8, -1.4, 0)
        glScalef(0.5, 0.5, 0.5)  # Уменьшаем в 2 раза
        
        # Включаем освещение
        glEnable(GL_LIGHTING)
        glEnable(GL_LIGHT0)
        light_pos = [2.0, 2.0, 2.0, 1.0]
        glLightfv(GL_LIGHT0, GL_POSITION, light_pos)
        
        glEnable(GL_COLOR_MATERIAL)
        glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
        
        # Куб
        glBegin(GL_QUADS)
        # Передняя грань (красная)
        glColor3f(1, 0.2, 0.2)
        glVertex3f(-0.5, -0.5,  0.5)
        glVertex3f( 0.5, -0.5,  0.5)
        glVertex3f( 0.5,  0.5,  0.5)
        glVertex3f(-0.5,  0.5,  0.5)
        
        # Задняя грань (зелёная)
        glColor3f(0.2, 1, 0.2)
        glVertex3f(-0.5, -0.5, -0.5)
        glVertex3f( 0.5, -0.5, -0.5)
        glVertex3f( 0.5,  0.5, -0.5)
        glVertex3f(-0.5,  0.5, -0.5)
        
        # Верхняя грань (синяя)
        glColor3f(0.2, 0.2, 1)
        glVertex3f(-0.5,  0.5, -0.5)
        glVertex3f( 0.5,  0.5, -0.5)
        glVertex3f( 0.5,  0.5,  0.5)
        glVertex3f(-0.5,  0.5,  0.5)
        
        # Нижняя грань (жёлтая)
        glColor3f(1, 1, 0.2)
        glVertex3f(-0.5, -0.5, -0.5)
        glVertex3f( 0.5, -0.5, -0.5)
        glVertex3f( 0.5, -0.5,  0.5)
        glVertex3f(-0.5, -0.5,  0.5)
        
        # Левая грань (пурпурная)
        glColor3f(1, 0.2, 1)
        glVertex3f(-0.5, -0.5, -0.5)
        glVertex3f(-0.5, -0.5,  0.5)
        glVertex3f(-0.5,  0.5,  0.5)
        glVertex3f(-0.5,  0.5, -0.5)
        
        # Правая грань (голубая)
        glColor3f(0.2, 1, 1)
        glVertex3f( 0.5, -0.5, -0.5)
        glVertex3f( 0.5, -0.5,  0.5)
        glVertex3f( 0.5,  0.5,  0.5)
        glVertex3f( 0.5,  0.5, -0.5)
        glEnd()
        
        glDisable(GL_LIGHTING)
        glDisable(GL_LIGHT0)
        glDisable(GL_COLOR_MATERIAL)
        
        glPopMatrix()
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
    
    def _draw_rotating_pyramid(self):
        """Рисует вращающуюся треугольную пирамиду в 2 раза меньшего размера."""
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        gluPerspective(45, self.width / self.height, 0.1, 100.0)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()
        
        # Позиционируем камеру
        gluLookAt(0, 0, 5, 0, 0, 0, 0, 1, 0)
        
        # Вращение и позиция (справа снизу)
        glRotatef(self.rotation_angle, 0, 1, 1)
        glTranslatef(1.8, -1.4, 0)
        glScalef(0.5, 0.5, 0.5)  # Уменьшаем в 2 раза
        
        # Включаем освещение
        glEnable(GL_LIGHTING)
        glEnable(GL_LIGHT0)
        light_pos = [2.0, 2.0, 2.0, 1.0]
        glLightfv(GL_LIGHT0, GL_POSITION, light_pos)
        
        glEnable(GL_COLOR_MATERIAL)
        glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
        
        # Пирамида (4 треугольника + основание)
        glBegin(GL_TRIANGLES)
        
        # Передняя грань (красная)
        glColor3f(1, 0.2, 0.2)
        glVertex3f(0, 0.6, 0)
        glVertex3f(-0.5, -0.4,  0.4)
        glVertex3f( 0.5, -0.4,  0.4)
        
        # Правая грань (зелёная)
        glColor3f(0.2, 1, 0.2)
        glVertex3f(0, 0.6, 0)
        glVertex3f( 0.5, -0.4,  0.4)
        glVertex3f( 0.5, -0.4, -0.4)
        
        # Задняя грань (синяя)
        glColor3f(0.2, 0.2, 1)
        glVertex3f(0, 0.6, 0)
        glVertex3f( 0.5, -0.4, -0.4)
        glVertex3f(-0.5, -0.4, -0.4)
        
        # Левая грань (жёлтая)
        glColor3f(1, 1, 0.2)
        glVertex3f(0, 0.6, 0)
        glVertex3f(-0.5, -0.4, -0.4)
        glVertex3f(-0.5, -0.4,  0.4)
        
        glEnd()
        
        # Основание (квадрат из двух треугольников)
        glBegin(GL_TRIANGLES)
        glColor3f(0.5, 0.5, 0.5)
        glVertex3f(-0.5, -0.4,  0.4)
        glVertex3f( 0.5, -0.4,  0.4)
        glVertex3f( 0.5, -0.4, -0.4)
        
        glVertex3f(-0.5, -0.4,  0.4)
        glVertex3f( 0.5, -0.4, -0.4)
        glVertex3f(-0.5, -0.4, -0.4)
        glEnd()
        
        glDisable(GL_LIGHTING)
        glDisable(GL_LIGHT0)
        glDisable(GL_COLOR_MATERIAL)
        
        glPopMatrix()
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
    
    def _draw_text_overlay(self, detection_result):
        """Рисует текст на кадре."""
        h, w = self.height, self.width
        text_overlay = np.zeros((h, w, 3), dtype=np.uint8)
        
        fps = detection_result.get('_fps', 0)
        
        if detection_result.get("valid", False):
            class_name = detection_result.get("class", "Unknown")
            confidence = detection_result.get("confidence", 0)
            
            recyclable = detection_result.get("recyclable")
            if recyclable is True:
                color = (0, 255, 0)
                rec_text = "RECYCLABLE"
            elif recyclable is False:
                color = (0, 0, 255)
                rec_text = "NON-RECYCLABLE"
            else:
                color = (255, 255, 0)
                rec_text = "UNKNOWN"
            
            label = f"Plastic: {class_name} ({confidence:.2f}) - {rec_text}"
            cv2.putText(text_overlay, label, (10, 50), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
            
            if self.show_recommendation:
                rec_line = f"Recycling: {rec_text}"
                cv2.putText(text_overlay, rec_line, (10, 90), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)
        else:
            cv2.putText(text_overlay, "No plastic detected", (10, 50), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (100, 100, 100), 2)
        
        if self.show_fps:
            cv2.putText(text_overlay, f"FPS: {fps}", (w - 120, 40), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
        
        return text_overlay
    
    def render(self, frame: np.ndarray, detection_result: dict) -> np.ndarray:
        current_time = time.time()
        delta = current_time - self.last_time
        self.last_time = current_time
        self.rotation_angle += delta * 50
        if self.rotation_angle > 360:
            self.rotation_angle -= 360

        frame_resized = cv2.resize(frame, (self.width, self.height))

        text_layer = self._draw_text_overlay(detection_result)
        
        combined = cv2.addWeighted(frame_resized, 1.0, text_layer, 1.0, 0)
        self._update_texture(combined)
        
        glfw.make_context_current(self.window)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        self._draw_background()
        
        if detection_result.get("valid", False):
            recyclable = detection_result.get("recyclable")
            if recyclable is True:
                self._draw_rotating_cube()
            elif recyclable is False:
                self._draw_rotating_pyramid()   
        glfw.swap_buffers(self.window)
        glfw.poll_events()
        
        if glfw.window_should_close(self.window):
            return None
        
        return combined
    
    def should_close(self) -> bool:
        return glfw.window_should_close(self.window) if self.window else True
    
    def stop(self):
        if self.window:
            glfw.destroy_window(self.window)
        glfw.terminate()