#!/usr/bin/env python3
"""
openage Sprite Animation Player

这个脚本演示如何解析和播放 openage 的精灵动画系统：
- .png 文件：精灵图（sprite sheet）
- .texture 文件：定义如何从 PNG 中切割子纹理
- .sprite 文件：定义动画的播放方式
"""

import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

try:
    import pygame
    PYGAME_AVAILABLE = True
except ImportError:
    PYGAME_AVAILABLE = False

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


@dataclass
class SubTexture:
    """子纹理定义"""
    index: int
    x: int
    y: int
    width: int
    height: int
    anchor_x: int
    anchor_y: int


@dataclass
class AnimationFrame:
    """动画帧定义"""
    frame_idx: int
    angle: int
    layer: int
    priority: int
    subtex_idx: int


@dataclass
class AnimationLayer:
    """动画层定义"""
    layer_id: int
    mode: str = "loop"
    position: int = 0
    time_per_frame: float = 0.1


@dataclass
class AngleDefinition:
    """角度定义"""
    angle: int
    mirror_from: Optional[int] = None


@dataclass
class TextureDefinition:
    """纹理定义"""
    version: int = 1
    imagefile: str = ""
    width: int = 0
    height: int = 0
    pxformat: str = "rgba8"
    subtextures: list = field(default_factory=list)


@dataclass
class SpriteDefinition:
    """精灵定义"""
    version: int = 2
    texture_file: str = ""
    scalefactor: float = 1.0
    layers: list = field(default_factory=list)
    angles: list = field(default_factory=list)
    frames: list = field(default_factory=list)


def parse_texture_file(filepath: str) -> TextureDefinition:
    """解析 .texture 文件"""
    texture = TextureDefinition()
    subtex_index = 0
    
    with open(filepath, 'r') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            parts = line.split()
            if not parts:
                continue
            
            cmd = parts[0]
            
            if cmd == 'version':
                texture.version = int(parts[1])
            elif cmd == 'imagefile':
                # 去掉引号
                texture.imagefile = parts[1].strip('"')
            elif cmd == 'size':
                texture.width = int(parts[1])
                texture.height = int(parts[2])
            elif cmd == 'pxformat':
                texture.pxformat = parts[1]
            elif cmd == 'subtex':
                subtex = SubTexture(
                    index=subtex_index,
                    x=int(parts[1]),
                    y=int(parts[2]),
                    width=int(parts[3]),
                    height=int(parts[4]),
                    anchor_x=int(parts[5]),
                    anchor_y=int(parts[6])
                )
                texture.subtextures.append(subtex)
                subtex_index += 1
    
    return texture


def parse_sprite_file(filepath: str) -> SpriteDefinition:
    """解析 .sprite 文件"""
    sprite = SpriteDefinition()
    
    with open(filepath, 'r') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            parts = line.split()
            if not parts:
                continue
            
            cmd = parts[0]
            
            if cmd == 'version':
                sprite.version = int(parts[1])
            elif cmd == 'texture':
                # texture 0 "filename.texture"
                sprite.texture_file = parts[2].strip('"')
            elif cmd == 'scalefactor':
                sprite.scalefactor = float(parts[1])
            elif cmd == 'layer':
                # layer 0 mode=loop position=20 time_per_frame=0.06975
                layer = AnimationLayer(layer_id=int(parts[1]))
                for param in parts[2:]:
                    if '=' in param:
                        key, value = param.split('=')
                        if key == 'mode':
                            layer.mode = value
                        elif key == 'position':
                            layer.position = int(value)
                        elif key == 'time_per_frame':
                            layer.time_per_frame = float(value)
                sprite.layers.append(layer)
            elif cmd == 'angle':
                # angle 45 或 angle 225 mirror_from=135
                angle_def = AngleDefinition(angle=int(parts[1]))
                for param in parts[2:]:
                    if '=' in param:
                        key, value = param.split('=')
                        if key == 'mirror_from':
                            angle_def.mirror_from = int(value)
                sprite.angles.append(angle_def)
            elif cmd == 'frame':
                # frame 0 0 0 0 0
                frame = AnimationFrame(
                    frame_idx=int(parts[1]),
                    angle=int(parts[2]),
                    layer=int(parts[3]),
                    priority=int(parts[4]),
                    subtex_idx=int(parts[5])
                )
                sprite.frames.append(frame)
    
    return sprite


class SpriteAnimation:
    """精灵动画播放器"""
    
    def __init__(self, sprite_path: str):
        """
        初始化动画播放器
        
        :param sprite_path: .sprite 文件的路径
        """
        self.sprite_path = Path(sprite_path)
        self.base_dir = self.sprite_path.parent
        
        # 解析文件
        self.sprite = parse_sprite_file(sprite_path)
        
        # 解析纹理文件
        texture_path = self.base_dir / self.sprite.texture_file
        self.texture = parse_texture_file(str(texture_path))
        
        # 加载图片
        image_path = self.base_dir / self.texture.imagefile
        self.image_path = str(image_path)
        
        # 构建帧索引：(angle, frame_idx) -> subtex_idx
        self.frame_map = {}
        for frame in self.sprite.frames:
            key = (frame.angle, frame.frame_idx)
            self.frame_map[key] = frame.subtex_idx
        
        # 构建角度映射
        self.angle_mirror = {}
        self.available_angles = []
        for angle_def in self.sprite.angles:
            self.available_angles.append(angle_def.angle)
            if angle_def.mirror_from is not None:
                self.angle_mirror[angle_def.angle] = angle_def.mirror_from
        
        # 计算每个角度的帧数
        self.frames_per_angle = {}
        for angle_def in self.sprite.angles:
            if angle_def.mirror_from is None:
                count = sum(1 for f in self.sprite.frames if f.angle == angle_def.angle)
                self.frames_per_angle[angle_def.angle] = count
            else:
                self.frames_per_angle[angle_def.angle] = self.frames_per_angle.get(
                    angle_def.mirror_from, 0
                )
    
    def get_time_per_frame(self) -> float:
        """获取每帧时间"""
        if self.sprite.layers:
            return self.sprite.layers[0].time_per_frame
        return 0.1
    
    def get_frame_count(self, angle: int) -> int:
        """获取指定角度的帧数"""
        return self.frames_per_angle.get(angle, 0)
    
    def get_subtexture(self, angle: int, frame_idx: int) -> tuple:
        """
        获取指定角度和帧的子纹理信息
        
        :return: (subtex, should_mirror)
        """
        # 检查是否需要镜像
        should_mirror = False
        actual_angle = angle
        
        if angle in self.angle_mirror:
            actual_angle = self.angle_mirror[angle]
            should_mirror = True
        
        # 获取子纹理索引
        key = (actual_angle, frame_idx)
        if key not in self.frame_map:
            return None, False
        
        subtex_idx = self.frame_map[key]
        subtex = self.texture.subtextures[subtex_idx]
        
        return subtex, should_mirror
    
    def print_info(self):
        """打印动画信息"""
        print(f"=== 精灵动画信息 ===")
        print(f"Sprite 文件: {self.sprite_path.name}")
        print(f"Texture 文件: {self.sprite.texture_file}")
        print(f"Image 文件: {self.texture.imagefile}")
        print(f"图片尺寸: {self.texture.width} x {self.texture.height}")
        print(f"子纹理数量: {len(self.texture.subtextures)}")
        print(f"缩放因子: {self.sprite.scalefactor}")
        print(f"每帧时间: {self.get_time_per_frame():.4f}s")
        print(f"可用角度: {self.available_angles}")
        print(f"镜像映射: {self.angle_mirror}")
        for angle in self.available_angles:
            print(f"  角度 {angle}°: {self.get_frame_count(angle)} 帧")


class PygamePlayer:
    """使用 Pygame 播放动画"""
    
    def __init__(self, animation: SpriteAnimation, scale: float = 2.0):
        self.animation = animation
        self.scale = scale
        
        pygame.init()
        
        # 加载精灵图
        self.spritesheet = pygame.image.load(animation.image_path)
        
        # 预先切割并缓存所有子纹理
        self.subtex_cache = {}
        for subtex in animation.texture.subtextures:
            rect = pygame.Rect(subtex.x, subtex.y, subtex.width, subtex.height)
            surface = self.spritesheet.subsurface(rect).copy()
            
            # 缩放
            if scale != 1.0:
                new_size = (int(subtex.width * scale), int(subtex.height * scale))
                surface = pygame.transform.scale(surface, new_size)
            
            self.subtex_cache[subtex.index] = {
                'normal': surface,
                'mirrored': pygame.transform.flip(surface, True, False),
                'anchor': (int(subtex.anchor_x * scale), int(subtex.anchor_y * scale))
            }
        
        # 计算窗口大小
        max_width = max(s.width for s in animation.texture.subtextures)
        max_height = max(s.height for s in animation.texture.subtextures)
        
        # 窗口布局：显示所有角度
        self.cell_width = int(max_width * scale) + 40
        self.cell_height = int(max_height * scale) + 60
        
        cols = 4
        rows = 2
        self.window_width = self.cell_width * cols
        self.window_height = self.cell_height * rows + 100
        
        self.screen = pygame.display.set_mode((self.window_width, self.window_height))
        pygame.display.set_caption(f"Sprite Player - {animation.sprite_path.name}")
        
        self.font = pygame.font.Font(None, 24)
        self.clock = pygame.time.Clock()
    
    def run(self):
        """运行动画播放器"""
        running = True
        start_time = time.time()
        current_angle_idx = 0
        show_all_angles = True
        paused = False
        manual_frame = 0
        
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_SPACE:
                        paused = not paused
                    elif event.key == pygame.K_TAB:
                        show_all_angles = not show_all_angles
                    elif event.key == pygame.K_LEFT:
                        current_angle_idx = (current_angle_idx - 1) % len(self.animation.available_angles)
                    elif event.key == pygame.K_RIGHT:
                        current_angle_idx = (current_angle_idx + 1) % len(self.animation.available_angles)
                    elif event.key == pygame.K_UP:
                        manual_frame = (manual_frame + 1) % 15
                    elif event.key == pygame.K_DOWN:
                        manual_frame = (manual_frame - 1) % 15
                    elif event.key == pygame.K_r:
                        start_time = time.time()
                        manual_frame = 0
            
            self.screen.fill((40, 44, 52))
            
            # 计算当前帧
            elapsed = time.time() - start_time
            time_per_frame = self.animation.get_time_per_frame()
            
            if paused:
                frame_idx = manual_frame
            else:
                frame_idx = int(elapsed / time_per_frame) % 15
            
            if show_all_angles:
                # 显示所有角度
                self._draw_all_angles(frame_idx)
            else:
                # 只显示当前选中的角度
                angle = self.animation.available_angles[current_angle_idx]
                self._draw_single_angle(angle, frame_idx)
            
            # 绘制控制说明
            self._draw_controls(frame_idx, paused, show_all_angles, current_angle_idx)
            
            pygame.display.flip()
            self.clock.tick(60)
        
        pygame.quit()
    
    def _draw_all_angles(self, frame_idx: int):
        """绘制所有角度的当前帧"""
        angles = self.animation.available_angles
        cols = 4
        
        for i, angle in enumerate(angles):
            col = i % cols
            row = i // cols
            
            center_x = col * self.cell_width + self.cell_width // 2
            center_y = row * self.cell_height + self.cell_height // 2 + 30
            
            # 绘制角度标签
            label = self.font.render(f"{angle}°", True, (200, 200, 200))
            label_rect = label.get_rect(center=(center_x, row * self.cell_height + 20))
            self.screen.blit(label, label_rect)
            
            # 绘制帧
            self._draw_frame(angle, frame_idx, center_x, center_y)
    
    def _draw_single_angle(self, angle: int, frame_idx: int):
        """绘制单个角度的动画"""
        center_x = self.window_width // 2
        center_y = self.window_height // 2 - 30
        
        # 绘制角度标签
        mirror_info = ""
        if angle in self.animation.angle_mirror:
            mirror_info = f" (镜像自 {self.animation.angle_mirror[angle]}°)"
        label = self.font.render(f"角度: {angle}°{mirror_info}", True, (200, 200, 200))
        label_rect = label.get_rect(center=(center_x, 50))
        self.screen.blit(label, label_rect)
        
        # 绘制帧
        self._draw_frame(angle, frame_idx, center_x, center_y)
    
    def _draw_frame(self, angle: int, frame_idx: int, center_x: int, center_y: int):
        """绘制指定帧"""
        subtex, should_mirror = self.animation.get_subtexture(angle, frame_idx)
        
        if subtex is None:
            return
        
        cache = self.subtex_cache[subtex.index]
        surface = cache['mirrored'] if should_mirror else cache['normal']
        anchor = cache['anchor']
        
        # 根据锚点计算绘制位置
        if should_mirror:
            draw_x = center_x - (surface.get_width() - anchor[0])
        else:
            draw_x = center_x - anchor[0]
        draw_y = center_y - anchor[1]
        
        self.screen.blit(surface, (draw_x, draw_y))
        
        # 绘制锚点标记
        pygame.draw.circle(self.screen, (255, 100, 100), (center_x, center_y), 3)
    
    def _draw_controls(self, frame_idx: int, paused: bool, show_all: bool, angle_idx: int):
        """绘制控制说明"""
        y = self.window_height - 80
        
        status = f"帧: {frame_idx}/14 | "
        status += "暂停" if paused else "播放中"
        status += f" | 模式: {'全部角度' if show_all else '单角度'}"
        if not show_all:
            status += f" | 当前角度: {self.animation.available_angles[angle_idx]}°"
        
        text = self.font.render(status, True, (150, 150, 150))
        self.screen.blit(text, (20, y))
        
        controls = "空格:暂停 | Tab:切换模式 | ←→:切换角度 | ↑↓:切换帧 | R:重置 | ESC:退出"
        text = self.font.render(controls, True, (100, 100, 100))
        self.screen.blit(text, (20, y + 25))


class PILPlayer:
    """使用 PIL 生成动画 GIF（备选方案）"""
    
    def __init__(self, animation: SpriteAnimation, scale: float = 2.0):
        self.animation = animation
        self.scale = scale
        self.image = Image.open(animation.image_path)
    
    def create_gif(self, output_path: str, angle: int = 0):
        """创建指定角度的 GIF 动画"""
        frames = []
        frame_count = self.animation.get_frame_count(angle)
        
        # 如果是镜像角度，使用源角度
        actual_angle = angle
        should_mirror = False
        if angle in self.animation.angle_mirror:
            actual_angle = self.animation.angle_mirror[angle]
            should_mirror = True
        
        for frame_idx in range(frame_count):
            subtex, _ = self.animation.get_subtexture(angle, frame_idx)
            if subtex is None:
                continue
            
            # 裁剪子纹理
            box = (subtex.x, subtex.y, subtex.x + subtex.width, subtex.y + subtex.height)
            frame_img = self.image.crop(box)
            
            # 缩放
            if self.scale != 1.0:
                new_size = (int(subtex.width * self.scale), int(subtex.height * self.scale))
                frame_img = frame_img.resize(new_size, Image.NEAREST)
            
            # 镜像
            if should_mirror:
                frame_img = frame_img.transpose(Image.FLIP_LEFT_RIGHT)
            
            frames.append(frame_img)
        
        if frames:
            duration = int(self.animation.get_time_per_frame() * 1000)
            frames[0].save(
                output_path,
                save_all=True,
                append_images=frames[1:],
                duration=duration,
                loop=0
            )
            print(f"GIF 已保存: {output_path}")
    
    def create_all_angles_gif(self, output_dir: str):
        """为所有角度创建 GIF"""
        os.makedirs(output_dir, exist_ok=True)
        
        for angle in self.animation.available_angles:
            output_path = os.path.join(output_dir, f"angle_{angle}.gif")
            self.create_gif(output_path, angle)


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='openage 精灵动画播放器')
    parser.add_argument('sprite_file', nargs='?', 
                       help='.sprite 文件路径')
    parser.add_argument('--scale', type=float, default=2.0,
                       help='缩放因子 (默认: 2.0)')
    parser.add_argument('--gif', action='store_true',
                       help='生成 GIF 而不是实时播放')
    parser.add_argument('--gif-dir', type=str, default='./output_gifs',
                       help='GIF 输出目录')
    parser.add_argument('--info', action='store_true',
                       help='只显示动画信息')
    
    args = parser.parse_args()
    
    # 默认使用示例文件
    if args.sprite_file is None:
        # 尝试找到示例文件
        script_dir = Path(__file__).parent.parent
        default_sprite = script_dir / "assets/converted/trial_base/data/game_entity/generic/archer/graphics/move_crossbowman.sprite"
        
        if default_sprite.exists():
            args.sprite_file = str(default_sprite)
        else:
            print("错误: 请提供 .sprite 文件路径")
            print("用法: python sprite_player.py <sprite_file>")
            return
    
    # 加载动画
    print(f"加载: {args.sprite_file}")
    animation = SpriteAnimation(args.sprite_file)
    animation.print_info()
    
    if args.info:
        return
    
    if args.gif:
        if not PIL_AVAILABLE:
            print("错误: 需要安装 Pillow 库来生成 GIF")
            print("运行: pip install Pillow")
            return
        
        player = PILPlayer(animation, args.scale)
        player.create_all_angles_gif(args.gif_dir)
    else:
        if not PYGAME_AVAILABLE:
            print("错误: 需要安装 pygame 库来实时播放")
            print("运行: pip install pygame")
            
            if PIL_AVAILABLE:
                print("\n检测到 Pillow，将生成 GIF 作为替代...")
                player = PILPlayer(animation, args.scale)
                player.create_all_angles_gif(args.gif_dir)
            return
        
        player = PygamePlayer(animation, args.scale)
        player.run()


if __name__ == '__main__':
    main()
