# openage Sprite Animation Player

这是一个用于解析和播放 openage 精灵动画的工具。

## 文件格式说明

openage 的精灵动画系统由三个文件组成：

```
┌─────────────────────┐
│    .sprite 文件     │  ← 动画定义（播放方式、角度、帧映射）
└──────────┬──────────┘
           │ 引用
           ▼
┌─────────────────────┐
│   .texture 文件     │  ← 纹理定义（如何从 PNG 切割子图）
└──────────┬──────────┘
           │ 引用
           ▼
┌─────────────────────┐
│     .png 文件       │  ← 精灵图（实际的图像数据）
└─────────────────────┘
```

## 安装依赖

```bash
cd test
pip install -r requirements.txt
```

或者单独安装：

```bash
# 实时播放（推荐）
pip install pygame

# 生成 GIF（可选）
pip install Pillow
```

## 使用方法

### 1. 实时播放动画（需要 pygame）

```bash
# 使用默认示例文件
python sprite_player.py

# 指定 .sprite 文件
python sprite_player.py /path/to/your/animation.sprite

# 调整缩放
python sprite_player.py --scale 3.0 /path/to/your/animation.sprite
```

### 控制键

| 按键 | 功能 |
|------|------|
| `空格` | 暂停/继续播放 |
| `Tab` | 切换显示模式（全部角度/单角度） |
| `←` `→` | 切换角度（单角度模式） |
| `↑` `↓` | 手动切换帧（暂停时） |
| `R` | 重置动画 |
| `ESC` | 退出 |

### 2. 生成 GIF 动画（需要 Pillow）

```bash
# 为所有角度生成 GIF
python sprite_player.py --gif /path/to/your/animation.sprite

# 指定输出目录
python sprite_player.py --gif --gif-dir ./my_gifs /path/to/animation.sprite
```

### 3. 只查看动画信息

```bash
python sprite_player.py --info /path/to/your/animation.sprite
```

## 文件格式详解

### .texture 文件

```
# openage texture definition file
version 1
imagefile "spritesheet.png"          # 引用的 PNG 文件
size 419 379                          # PNG 尺寸
pxformat rgba8 cbits=True             # 像素格式
subtex 103 230 28 51 19 38           # x y width height anchor_x anchor_y
subtex 73 230 29 51 19 38
...
```

### .sprite 文件

```
# openage sprite definition file
version 2
texture 0 "spritesheet.texture"       # 引用的 texture 文件
scalefactor 1.0                       # 缩放因子

# 层定义
layer 0 mode=loop position=20 time_per_frame=0.06975

# 角度定义（8个方向）
angle 0
angle 45
angle 90
angle 135
angle 180
angle 225 mirror_from=135             # 镜像角度
angle 270 mirror_from=90
angle 315 mirror_from=45

# 帧定义: frame <帧序号> <角度> <层> <优先级> <子纹理索引>
frame 0 0 0 0 0
frame 1 0 0 0 1
...
```

## 示例

```bash
# 播放弩手移动动画
python sprite_player.py ../assets/converted/trial_base/data/game_entity/generic/archer/graphics/move_crossbowman.sprite

# 播放弩手攻击动画
python sprite_player.py ../assets/converted/trial_base/data/game_entity/generic/archer/graphics/attack_crossbowman.sprite
```

## 代码说明

主要类：

- `TextureDefinition` - 纹理文件数据结构
- `SpriteDefinition` - 精灵文件数据结构
- `SpriteAnimation` - 动画加载和帧查询
- `PygamePlayer` - 使用 pygame 实时播放
- `PILPlayer` - 使用 PIL 生成 GIF
