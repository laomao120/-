"""
时空旅者 - Time Traveler v6.4
圆球攻击：消耗10 charge抛1球，本体球跟随物理飞行，落地稳定后失去攻击性
运行: python time_traveler_playable.py
"""
import sys, os, math, pygame

# ==================== 常量 ====================
SCREEN_W, SCREEN_H = 1200, 700
FPS = 60

WHITE = (255, 255, 255)
RED = (200, 50, 50)
GREEN = (50, 200, 50)
GOLD = (255, 215, 0)
NEON_BLUE = (0, 200, 255)
CYAN = (0, 255, 255)
PURPLE = (150, 50, 200)

GRAVITY = 0.6
GROUND_Y = 600

# 三段进化
STAGES = {
    'adult':   {'charge_min': 70, 'speed': 5,   'jump': -14, 'name': '成年体', 'color': (0, 200, 80),
                'scale': 1.0, 'body_size': 64},
    'juvenile':{'charge_min': 40, 'speed': 6,   'jump': -12.6, 'name': '少年体', 'color': (150, 50, 200),
                'scale': 0.8, 'body_size': 52},
    'baby':    {'charge_min': 0,  'speed': 7.5, 'jump': -9.8,  'name': '幼年体', 'color': (255, 100, 200),
                'scale': 0.6, 'body_size': 40},
}

# 攻击参数
ATK_CHARGE_COST = 10        # 每次攻击消耗电量
ATK_INIT_VX = 6              # 圆球初速度X（与角色行走速度接近）
ATK_INIT_VY = -5             # 圆球初速度Y（向上抛）
BALL_RADIUS = 12            # 圆球半径
BALL_RECOVER = ATK_CHARGE_COST  # 拾取一个圆球恢复电量
BALL_SETTLE_FRAMES = 15     # 落地后稳定帧数（vx 趋零后）
BALL_LIFE_FRAMES = 600      # 稳定后最多存活帧（约10秒），超出自动消失


def _load_font(size):
    fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "msyh.ttc")
    return pygame.font.Font(fp, size) if os.path.exists(fp) else pygame.font.SysFont("microsoftyahei", size)


def _load_all(dirpath, prefixes):
    """加载一组精灵图"""
    imgs = []
    for p in prefixes:
        path = os.path.join(dirpath, p)
        if os.path.exists(path):
            imgs.append(pygame.image.load(path).convert_alpha())
    return imgs


# ==================== 圆球类 ====================
class Ball:
    """抛出的圆球 — 抛物线飞行，击中/落地后静止在地面等待拾取
    is_core=True 表示这是玩家本体球，落地后玩家恢复操作"""
    def __init__(self, x, y, vx, vy, stage, is_core=False, order=0):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.stage = stage
        self.ft = 0
        self.landed = False
        self.settled = False      # 落地静止后设为 True
        self.collected = False    # 被拾取或本体归位
        self.is_core = is_core    # 是否为本体球
        self.alive = True
        self.radius = BALL_RADIUS
        self.order = order        # 发射顺序（FIFO）
        self.settle_ft = 0        # 稳定后计时帧

    def update(self, plats=None):
        if not self.alive or self.collected:
            return
        # 稳定后超时自动消失
        if self.settled and self.ft > BALL_LIFE_FRAMES:
            self.alive = False
            return
        if self.settled:
            return
        self.ft += 1
        self.vy += GRAVITY
        old_x, old_y = self.x, self.y
        old_bottom = old_y + self.radius * 2
        self.x += self.vx
        self.y += self.vy
        
        # 球体碰撞检测（用 plats）
        if plats:
            br = self.rect()
            new_bottom = br.bottom
            for p in plats:
                px, py, pw, ph = p.x, p.y, p.w, p.h
                cx = br.centerx
                # 顶部碰撞（从上方落到平台，含穿透检测）
                above = old_bottom <= py
                if (cx > px and cx < px + pw and self.vy >= 0 and
                    ((above and new_bottom > py) or
                     (above and old_bottom + abs(self.vy) > py))):
                    self.y = py - self.radius
                    self._landed()
                    break
            # 侧面碰撞（独立循环，避免顶部碰撞后的 break 影响）
            if not self.landed:
                for p in plats:
                    px, py, pw, ph = p.x, p.y, p.w, p.h
                    br = self.rect()
                    if (br.left < px + pw and br.right > px and
                        br.top < py + ph and br.bottom > py and
                        not (old_bottom <= py and self.vy >= 0 and
                             br.centerx > px and br.centerx < px + pw)):
                        if self.vx > 0 and old_x + self.radius < px:
                            self.x = px - self.radius
                            self.vx = -self.vx * 0.5
                            br = self.rect()
                        elif self.vx < 0 and old_x - self.radius > px + pw:
                            self.x = px + pw + self.radius
                            self.vx = -self.vx * 0.5
                            br = self.rect()
        # 地面
        ground = GROUND_Y - 10
        if self.y >= ground:
            self.y = ground
            self._landed()
        # 屏幕边缘反弹（稳定后不反弹）
        if not self.settled:
            if self.x < self.radius or self.x > SCREEN_W - self.radius:
                self.vx = -self.vx * 0.5
                self.x = max(self.radius, min(self.x, SCREEN_W - self.radius))
        # 稳定判定：每帧检查
        if self.landed and abs(self.vx) < 0.1 and not self.settled:
            self.settle_ft += 1
            if self.settle_ft >= BALL_SETTLE_FRAMES:
                self.settled = True
        # 稳定后超时自动消失
        elif self.settled and self.ft > BALL_LIFE_FRAMES:
            self.alive = False

    def _landed(self):
        """球落地公共逻辑"""
        self.landed = True
        self.vy = 0
        self.vx *= 0.9
        if abs(self.vx) < 0.1:
            self.vx = 0

    def rect(self):
        return pygame.Rect(int(self.x - self.radius), int(self.y - self.radius),
                           self.radius * 2, self.radius * 2)

    def draw(self, scr):
        if not self.alive or self.collected:
            return
        # 本体球用紫色光晕，普通球用金色
        if self.is_core:
            base_color = PURPLE
            glow_color = (150, 100, 255)
        else:
            base_color = GOLD
            glow_color = (255, 230, 100)
        # 发光效果
        pulse = 0.8 + 0.2 * math.sin(self.ft * 0.15)
        r, g, b = base_color
        
        # 稳定后降低亮度，即将消失时闪烁
        if self.settled:
            remaining = BALL_LIFE_FRAMES - self.ft
            if remaining < 60:  # 最后1秒闪烁
                if self.ft % 10 < 5:
                    pulse = 0.3
                else:
                    return  # 半透明闪烁
            elif remaining < 120:  # 最后2秒降低亮度
                pulse = 0.5
        
        pygame.draw.circle(scr, (int(r*pulse), int(g*pulse), int(b*pulse)),
                           (int(self.x), int(self.y)), self.radius + 2)
        pygame.draw.circle(scr, (r, g, b), (int(self.x), int(self.y)), self.radius)
        pygame.draw.circle(scr, WHITE, (int(self.x), int(self.y)), self.radius - 3)
        # 稳定后加个半透明光晕提示即将消失
        if self.settled:
            glow = pygame.Surface((self.radius * 4, self.radius * 4), pygame.SRCALPHA)
            alpha = int(30 * pulse)
            pygame.draw.circle(glow, (*glow_color, alpha), (self.radius * 2, self.radius * 2), self.radius * 2)
            scr.blit(glow, (int(self.x - self.radius * 2), int(self.y - self.radius * 2)))


# ==================== 玩家类 ====================
class Player:
    def __init__(self, x, y):
        self.start_x, self.start_y = x, y
        self.reset()

    def reset(self):
        self.x, self.y = self.start_x, self.start_y
        self.w, self.h = 64, 64
        self.vx, self.vy = 0, 0
        self.on_ground = False
        self.hp = 100
        self.max_hp = 100
        self.right = True
        self.atk_cd = 0
        self.inv = False
        self.inv_timer = 0
        self.frame, self.frame_t = 0, 0
        self.state = "idle"

        # 电量系统
        self.charge = 100
        self.stage = 'adult'
        self.charge_regen_rate = 0.03

        # 时间能力
        self.time_phase = "present"
        self.phase_cd = 0
        self.slow_active = False
        self.slow_cd = 0
        self.slow_start = 0

        # 操作锁：本体球抛出后不可操作，落地后恢复
        self.can_act = True

        # 精灵图
        sd = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "Assets", "sprites", "player", "player_001")
        self.sprites = {}
        for phase, prefix in [('adult', ''), ('juvenile', 'juvenile_'), ('baby', 'baby_')]:
            self.sprites[phase] = {
                'idle':   _load_all(sd, [f"{prefix}idle_{i}.png" for i in range(4)]),
                'walk':   _load_all(sd, [f"{prefix}walk_{i}.png" for i in range(4)]),
                'attack': _load_all(sd, [f"{prefix}attack_{i}.png" for i in range(3)]),
                'jump':   _load_all(sd, [f"{prefix}jump.png"]),
                'hit':    _load_all(sd, [f"{prefix}hit.png"]),
            }
        self._update_stage()

    def _player_land(self):
        """玩家落地公共逻辑"""
        self.on_ground = True
        self.vy = 0
        self.vx *= 0.9
        if abs(self.vx) < 0.1:
            self.vx = 0

    def _update_stage(self):
        if self.charge >= 70: self.stage = 'adult'
        elif self.charge >= 40: self.stage = 'juvenile'
        else: self.stage = 'baby'
        cfg = STAGES[self.stage]
        self.w = cfg['body_size']
        self.h = cfg['body_size']
        self.speed = cfg['speed']
        self.jump_power = cfg['jump']
        self.scale = cfg['scale']

    def get_sprites(self):
        return self.sprites.get(self.stage, self.sprites['adult'])

    def update(self, keys, plats, enemies, bm, jump=False, atk=False, slow=False, phase=False):
        # 操作锁：本体球在空中时玩家不可操作
        if not self.can_act:
            # 应用重力跟随球一起飞行（和 Ball.update 完全一致）
            self.vy += GRAVITY
            old_x, old_y = self.x, self.y
            old_bottom = old_y + self.h
            self.x += self.vx
            self.y += self.vy

            # 玩家平台碰撞（和 Ball 顶部碰撞逻辑一致）
            for p in plats:
                px, py, pw, ph = p.x, p.y, p.w, p.h
                # 顶部碰撞（从上方落到平台）
                above = old_bottom <= py
                if (self.x + self.w > px and self.x < px + pw and
                    self.vy >= 0 and
                    ((above and self.y + self.h > py) or
                     (above and old_bottom + abs(self.vy) > py))):
                    self.y = py - self.h
                    self._player_land()
                    break
                # 侧面碰撞
                if (self.x + self.w > px and self.x < px + pw and
                    self.y + self.h > py and self.y < py + ph and
                    not (above and self.vy >= 0 and
                         self.x + self.w > px and self.x < px + pw)):
                    if self.vx > 0 and old_x + self.w < px:
                        self.x = px - self.w
                        self._player_land()
                    elif self.vx < 0 and old_x > px + pw:
                        self.x = px + pw
                        self._player_land()

            # 地面
            ground = GROUND_Y - 10
            if self.y >= ground:
                self.y = ground
                self._player_land()

            # 屏幕边缘反弹
            if self.x < 0 or self.x > SCREEN_W - self.w:
                self.vx = -self.vx * 0.5
                self.x = max(0, min(self.x, SCREEN_W - self.w))

            # 只更新时间和冷却
            if self.phase_cd > 0: self.phase_cd -= 1
            if self.atk_cd > 0: self.atk_cd -= 1
            if self.inv:
                self.inv_timer -= 1
                if self.inv_timer <= 0: self.inv = False
            if self.slow_cd > 0: self.slow_cd -= 1
            if self.slow_active:
                if pygame.time.get_ticks() - self.slow_start > 3000:
                    self.slow_active = False
                    self.slow_cd = 300
            return

        # 冷却
        if self.phase_cd > 0: self.phase_cd -= 1
        if self.atk_cd > 0: self.atk_cd -= 1
        if self.inv:
            self.inv_timer -= 1
            if self.inv_timer <= 0: self.inv = False
        if self.slow_cd > 0: self.slow_cd -= 1
        if self.slow_active:
            if pygame.time.get_ticks() - self.slow_start > 3000:
                self.slow_active = False
                self.slow_cd = 300

        ts = 0.3 if self.slow_active else 1.0
        spd = self.speed * ts

        # 移动（移动仍用 get_pressed 持续响应）
        self.vx = 0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            self.vx = -spd
            self.right = True
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            self.vx = spd
            self.right = False

        # 跳跃：事件驱动，每按一次跳一次
        if jump and self.on_ground and self.can_act:
            self.vy = self.jump_power
            self.on_ground = False

        # 攻击: 事件驱动，每按一次抛一个球
        if atk and self.atk_cd == 0 and self.charge >= ATK_CHARGE_COST:
            self._attack(bm)

        # 时间切换: 事件驱动
        if phase and self.phase_cd == 0:
            phases = ["past", "present", "future"]
            i = phases.index(self.time_phase)
            self.time_phase = phases[(i + 1) % 3]
            self.phase_cd = 20

        # 时间减速: 事件驱动
        if slow and self.slow_cd == 0 and not self.slow_active:
            self.slow_active = True
            self.slow_cd = 300
            self.slow_start = pygame.time.get_ticks()

        # 自动回复
        self.charge = min(100, self.charge + self.charge_regen_rate)
        self._update_stage()

        # 物理
        self.vy += GRAVITY
        self.y += self.vy
        self.x += self.vx

        # 状态
        if not self.on_ground:
            self.state = "jump"
        elif self.vx != 0:
            self.state = "walk"
        else:
            self.state = "idle"

        # 平台碰撞
        self.on_ground = False
        for p in plats:
            if (self.x < p.x + p.w and self.x + self.w > p.x and
                self.y < p.y + p.h and self.y + self.h > p.y):
                if self.vy > 0 and self.y < p.y:
                    self.y = p.y - self.h
                    self.on_ground = True
                    self._player_land()
                elif self.vy < 0:
                    self.y = p.y + p.h
                    self.vy = 0
                    self.on_ground = True

        self.x = max(0, min(self.x, SCREEN_W - self.w))
        if self.y > SCREEN_H:
            self.x, self.y = self.start_x, self.start_y
            self.vx, self.vy = 0, 0
            self.hp -= 10

        # 动画
        self.frame_t += 1
        if self.frame_t >= 8:
            self.frame = (self.frame + 1) % 4
            self.frame_t = 0

    def _attack(self, bm):
        """抛出圆球：消耗 10 charge，抛出一个普通球
        当 charge < 10 时无法攻击
        本体球：玩家跟随球一起以相同物理飞出"""
        if self.charge < ATK_CHARGE_COST:
            return
        self.charge -= ATK_CHARGE_COST
        self._update_stage()
        self.atk_cd = 12
        # 本体的 charge 决定了是否抛本体球：如果 charge 不够抛第二次，这个球就是本体
        is_core = (self.charge < ATK_CHARGE_COST)
        # 圆球从玩家中心抛出，带初速度（方向跟随玩家朝向）
        bx = self.x + self.w // 2
        by = self.y + self.h // 2
        vx = ATK_INIT_VX if self.right else -ATK_INIT_VX
        vy = ATK_INIT_VY
        ball = Ball(bx, by, vx, vy, self.stage, is_core=is_core, order=len(bm.balls))
        bm.balls.append(ball)
        # 本体球：玩家跟随球一起飞出
        if is_core:
            self.can_act = False
            self.vx = ball.vx
            self.vy = ball.vy
            self.x = ball.x - self.w // 2
            self.y = ball.y - self.h // 2
            self.on_ground = False
        # 如果是本体球，锁定玩家操作
        if is_core:
            self.can_act = False

    def take_damage(self, d):
        if not self.inv:
            self.hp -= d
            self.inv = True
            self.inv_timer = 40
            return self.hp <= 0
        return False

    def pickup_ball(self, charge):
        """拾取圆球恢复体型"""
        self.charge = min(100, self.charge + charge)
        self._update_stage()

    def draw(self, scr):
        sp = self.get_sprites()
        img_list = sp.get(self.state, sp.get('idle', []))
        if not img_list:
            col = STAGES[self.stage]['color']
            if self.slow_active: col = CYAN
            if self.inv and self.frame % 2 == 0: return
            pygame.draw.rect(scr, col, (self.x, self.y, self.w, self.h))
            return

        if self.state == "jump":
            idx = 0
        else:
            idx = self.frame % len(img_list)
        img = img_list[idx]

        if self.inv and self.frame % 2 == 0:
            return

        # 缩放匹配当前阶段体型
        orig_w, orig_h = img.get_width(), img.get_height()
        if orig_w > 0 and orig_h > 0:
            scale = self.w / max(orig_w, 1)
            img = pygame.transform.smoothscale(img, (int(orig_w * scale), int(orig_h * scale)))

        if not self.right:
            img = pygame.transform.flip(img, True, False)
        scr.blit(img, (self.x, self.y))


# ==================== 平台 ====================
class Plat:
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h
    def draw(self, scr):
        pygame.draw.rect(scr, (80, 80, 80), (self.x, self.y, self.w, self.h))
        pygame.draw.rect(scr, (140, 140, 140), (self.x, self.y, self.w, self.h), 2)


# ==================== 敌人 ====================
class Enemy:
    def __init__(self, x, y, etype="patrol"):
        self.x, self.y = x, y
        self.w, self.h = 48, 64
        self.ox = x
        self.dist = 100
        self.dir = 1
        self.hit = 0
        self.ft = 0
        self.atk_cd = 0
        self.bullets = []
        self.type = etype

        sd = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "Assets", "sprites", "enemies", etype)
        self.sprite_list = _load_all(sd, [f"idle_{i}.png" for i in range(4)])

        if etype == 'patrol':
            self.hp, self.max_hp, self.dmg, self.spd = 30, 30, 10, 2
        elif etype == 'shooter':
            self.hp, self.max_hp, self.dmg, self.spd = 20, 20, 8, 1.5
        elif etype == 'boss':
            self.hp, self.max_hp, self.dmg, self.spd = 80, 80, 15, 1.8
            self.w, self.h = 72, 80

    def update(self):
        if self.hit > 0: self.hit -= 1
        if self.atk_cd > 0: self.atk_cd -= 1
        self.x += self.spd * self.dir
        if abs(self.x - self.ox) > self.dist:
            self.dir *= -1
        if self.type == 'shooter' and self.atk_cd == 0:
            self.bullets.append({'x': self.x, 'y': self.y + 20, 'vx': 5*self.dir, 'vy': 0, 'life': 60})
            self.atk_cd = 60
        for b in self.bullets[:]:
            b['x'] += b['vx']; b['y'] += b['vy']; b['vy'] += 0.3; b['life'] -= 1
            if b['life'] <= 0 or b['x'] < 0 or b['x'] > SCREEN_W or b['y'] > SCREEN_H:
                self.bullets.remove(b)
        self.ft += 1

    def take_damage(self, d):
        self.hp -= d
        self.hit = 8
        return self.hp <= 0

    def draw(self, scr):
        for b in self.bullets:
            pygame.draw.circle(scr, (255, 100, 0), (int(b['x']), int(b['y'])), 6)
        if self.sprite_list:
            idx = (self.ft // 10) % len(self.sprite_list)
            img = self.sprite_list[idx]
            if self.dir < 0: img = pygame.transform.flip(img, True, False)
            if self.hit > 0:
                ov = pygame.Surface(img.get_size(), pygame.SRCALPHA)
                ov.fill((255, 0, 0, 100))
                img.blit(ov, (0, 0))
            scr.blit(img, (self.x, self.y))
        else:
            c = {"patrol": RED, "shooter": PURPLE, "boss": (200, 0, 0)}.get(self.type, RED)
            if self.hit > 0: c = WHITE
            pygame.draw.rect(scr, c, (self.x, self.y, self.w, self.h))
        r = self.hp / self.max_hp
        by = self.y - 8
        pygame.draw.rect(scr, (80, 0, 0), (self.x, by, self.w, 4))
        pygame.draw.rect(scr, GREEN, (self.x, by, int(self.w * r), 4))

    def rect(self):
        return pygame.Rect(self.x, self.y, self.w, self.h)


# ==================== 战斗管理器 ====================
class BattleMgr:
    def __init__(self):
        self.dmg_nums = []
        self.balls = []

    def update(self, player, plats):
        core_collected = False
        for b in self.balls[:]:
            b.update(plats)
            # 本体球落地后标记归位
            if b.landed and b.is_core and not b.collected:
                b.collected = True  # 本体归位
                self._add_dmg(int(b.x), int(b.y) - 20, "本体归位!", False)
            if b.collected and b.is_core:
                core_collected = True
        # 本体球已归位且玩家也落地后恢复操作
        if core_collected and player.on_ground:
            player.can_act = True
        # 拾取检测（仅普通球，按发射顺序 FIFO）
        if player.on_ground and player.can_act:
            p_rect = pygame.Rect(player.x, player.y, player.w, player.h)
            # 收集所有可拾取的球，按 order 排序
            pickable = [b for b in self.balls[:]
                        if b.landed and b.alive and not b.collected and not b.is_core
                        and p_rect.colliderect(b.rect())]
            pickable.sort(key=lambda x: x.order)
            # 按顺序拾取最近的球
            for b in pickable:
                b.collected = True
                player.pickup_ball(BALL_RECOVER)
                self._add_dmg(int(b.x), int(b.y) - 20, "+10", False)
                break  # 每帧只拾取一个
        # 伤害数字
        for d in self.dmg_nums[:]:
            d[0] += d[2]; d[1] += d[3]; d[3] *= 0.95; d[4] -= 1
            if d[4] <= 0: self.dmg_nums.remove(d)

    def hit_enemy(self, ball, enemy):
        dmg = 20
        if enemy.take_damage(dmg):
            for _ in range(10):
                self._add_dmg(enemy.x + enemy.w//2, enemy.y + enemy.h//2, enemy.max_hp, True)
            return True
        else:
            self._add_dmg(enemy.x + enemy.w//2, enemy.y, dmg)
            return False

    def _add_dmg(self, x, y, val, crit=False):
        self.dmg_nums.append([x, y, 0, -2, 50, val, crit])

    def draw(self, scr):
        for b in self.balls:
            b.draw(scr)
        for d in self.dmg_nums:
            f = _load_font(max(12, int(18 * d[4] / 50)))
            c = GOLD if d[6] else RED
            scr.blit(f.render(str(d[5]), True, c), (int(d[0]), int(d[1])))


# ==================== 游戏主类 ====================
class Game:
    def __init__(self):
        pygame.display.set_caption("时空旅者 Time Traveler")
        self.scr = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        self.clock = pygame.time.Clock()
        self.big_f = _load_font(36)
        self.sm_f = _load_font(24)
        self.xs_f = _load_font(18)
        self.player = Player(100, 300)
        self.plats, self.enemies = [], []
        self.bm = BattleMgr()
        self.paused = self.over = False
        # 按键触发标记（KEYDOWN 事件驱动，每按一次只响应一次）
        self._jump_triggered = False
        self._atk_triggered = False
        self._slow_triggered = False
        self._phase_triggered = False
        self.create_level()

    def create_level(self):
        self.plats = [
            Plat(0, GROUND_Y, 1200, 100),
            Plat(300, 500, 150, 20),
            Plat(600, 400, 150, 20),
            Plat(900, 300, 150, 20),
            Plat(150, 350, 100, 20),
            Plat(750, 200, 100, 20),
        ]
        self.enemies = [
            Enemy(400, GROUND_Y - 70, "patrol"),
            Enemy(700, GROUND_Y - 70, "patrol"),
            Enemy(950, 250, "patrol"),
            Enemy(200, GROUND_Y - 70, "shooter"),
            Enemy(850, GROUND_Y - 70, "boss"),
        ]

    def run(self):
        print("🎮 时空旅者 v6.4 启动!")
        while True:
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_ESCAPE:
                        self.paused = not self.paused
                    if ev.key == pygame.K_r and self.over:
                        self._reset()
                    # 事件驱动：每按一次只触发一次
                    if ev.key == pygame.K_w or ev.key == pygame.K_UP:
                        self._jump_triggered = True
                    if ev.key == pygame.K_j:
                        self._atk_triggered = True
                    if ev.key == pygame.K_e:
                        self._slow_triggered = True
                    if ev.key == pygame.K_r:
                        self._phase_triggered = True

            if self.paused or self.over:
                self._draw(); self.clock.tick(FPS); continue

            keys = pygame.key.get_pressed()
            self.player.update(keys, self.plats, self.enemies, self.bm,
                               jump=self._jump_triggered, atk=self._atk_triggered,
                               slow=self._slow_triggered, phase=self._phase_triggered)
            # 消费触发标记
            self._jump_triggered = False
            self._atk_triggered = False
            self._slow_triggered = False
            self._phase_triggered = False

            # 更新敌人
            for e in self.enemies[:]:
                e.update()
                # 敌人碰玩家
                if e.rect().collidepoint(self.player.x + self.player.w//2, self.player.y + self.player.h//2):
                    if self.player.take_damage(e.dmg):
                        self.over = True
                # 射手子弹
                for b in e.bullets[:]:
                    if pygame.Rect(b['x']-6, b['y']-6, 12, 12).colliderect(
                            pygame.Rect(self.player.x, self.player.y, self.player.w, self.player.h)):
                        if self.player.take_damage(e.dmg):
                            self.over = True
                        e.bullets.remove(b)

            # 圆球击中敌人（仅未稳定的球才有攻击性）
            for ball in self.bm.balls[:]:
                if not ball.alive or ball.settled: continue
                b_rect = ball.rect()
                for e in self.enemies[:]:
                    if b_rect.colliderect(e.rect()):
                        if self.bm.hit_enemy(ball, e):
                            self.enemies.remove(e)
                        ball.landed = True
                        ball.vx = 0
                        break

            self.bm.update(self.player, self.plats)
            self._draw()
            self.clock.tick(FPS)

    def _reset(self):
        self.player = Player(100, 300)
        self.bm = BattleMgr()
        self.create_level()
        self.over = False

    def _draw(self):
        bg = {"past": (40, 30, 20), "present": (20, 20, 40), "future": (30, 10, 40)}
        self.scr.fill(bg.get(self.player.time_phase, (20, 20, 40)))
        for i in range(50):
            pygame.draw.circle(self.scr, WHITE,
                               ((i*137) % SCREEN_W, (i*97) % SCREEN_H), (i%3)+1)
        for p in self.plats: p.draw(self.scr)
        for e in self.enemies: e.draw(self.scr)
        self.player.draw(self.scr)
        self.bm.draw(self.scr)
        self._hud()

        if self.paused:
            ov = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 150))
            self.scr.blit(ov, (0, 0))
            t = self.big_f.render("暂 停", True, WHITE)
            self.scr.blit(t, t.get_rect(center=(SCREEN_W//2, SCREEN_H//2)))
        if self.over:
            ov = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 180))
            self.scr.blit(ov, (0, 0))
            t = self.big_f.render("游 戏 结 束", True, RED)
            self.scr.blit(t, t.get_rect(center=(SCREEN_W//2, 250)))
            t2 = self.sm_f.render("按 R 重新开始", True, WHITE)
            self.scr.blit(t2, t2.get_rect(center=(SCREEN_W//2, 320)))
        pygame.display.flip()

    def _hud(self):
        p = self.player
        # 血条
        pygame.draw.rect(self.scr, (50,50,50), (20, 20, 200, 20))
        hr = p.hp / p.max_hp
        hc = GREEN if hr > 0.5 else GOLD if hr > 0.25 else RED
        pygame.draw.rect(self.scr, hc, (20, 20, int(200*hr), 20))
        self.scr.blit(self.xs_f.render(f"HP: {p.hp}/{p.max_hp}", True, WHITE), (22, 22))

        # 电量条 + 体型指示
        cb_y = 46
        pygame.draw.rect(self.scr, (50,50,50), (20, cb_y, 200, 12))
        cc = STAGES[p.stage]['color']
        pygame.draw.rect(self.scr, cc, (20, cb_y, int(200*p.charge/100), 12))
        self.scr.blit(self.xs_f.render(f"{STAGES[p.stage]['name']} {p.charge:.0f}%", True, WHITE), (22, cb_y-1))

        # 攻击冷却
        ay = 66
        if not self.player.can_act:
            self.scr.blit(self.sm_f.render("本体飞行中...", True, PURPLE), (20, ay))
        elif p.atk_cd > 0:
            self.scr.blit(self.sm_f.render(f"冷却: {p.atk_cd}", True, GOLD), (20, ay))
        elif p.charge < ATK_CHARGE_COST:
            self.scr.blit(self.sm_f.render("电量不足!", True, (255,100,100)), (20, ay))
        else:
            self.scr.blit(self.sm_f.render("攻击就绪 [J]", True, GREEN), (20, ay))

        # 时间
        self.scr.blit(self.xs_f.render(f"时间: {p.time_phase}", True, WHITE), (SCREEN_W-120, 20))
        if p.slow_active:
            self.scr.blit(self.xs_f.render("⏱ 减速中", True, CYAN), (SCREEN_W-120, 42))

        # 底部说明
        ctrl = self.xs_f.render("W跳跃 A/D移动 J攻击 R时间 E减速 ESC暂停", True, (150,150,150))
        self.scr.blit(ctrl, (SCREEN_W//2 - ctrl.get_width()//2, SCREEN_H - 25))
        self.scr.blit(self.xs_f.render("v6.4 - 稳定后失活+FIFO拾取", True, (100,100,100)),
                      (SCREEN_W//2 - ctrl.get_width()//2, SCREEN_H - 8))


if __name__ == "__main__":
    pygame.init()
    pygame.display.set_caption("时空旅者 Time Traveler")
    game = Game()
    game.run()
