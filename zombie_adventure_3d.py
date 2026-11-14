from ursina import *
import random
import math

app = Ursina()
window.title = "Battle Survival 3D"
window.borderless = False
window.fps_counter.enabled = True
window.color = color.rgb(28, 38, 50)


def ar(text):
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))
    except Exception:
        return text

WORLD_SIZE = 40
MAX_HEALTH = 100
SAFE_ZONE_START = 32
SAFE_ZONE_MIN = 8
PLAYER_SPEED = 8
JUMP_SPEED = 10
GRAVITY = 22
BULLET_SPEED = 30

# العالم
Sky()
AmbientLight(color=color.rgba(150, 150, 170, 255))
sun = DirectionalLight(color=color.rgba(255, 228, 180, 255))
sun.look_at(Vec3(1, -2, -1))

Entity(model="cube", color=color.rgb(65, 110, 70), scale=(120, 1, 120), position=(0, -0.6, 0), collider="box")
for x in range(-30, 35, 10):
    for z in range(-30, 35, 10):
        if abs(x) < 10 and abs(z) < 10:
            continue
        house = Entity(model="cube", color=color.rgb(110, 120, 130), scale=(5, 3, 4), position=(x, 1.5, z), collider="box")
        Entity(model="cube", color=color.rgb(90, 60, 55), scale=(5.4, 0.4, 4.4), position=(x, 3.3, z))
        lamp = Entity(model="sphere", color=color.rgb(255, 220, 140), scale=0.25, position=(x, 3.5, z))
        PointLight(parent=lamp, color=color.rgb(255, 200, 110), intensity=0.7, range=12)

safe_zone = Entity(model="cylinder", color=color.rgba(90, 220, 255, 90), scale=(SAFE_ZONE_START * 2, 0.2, SAFE_ZONE_START * 2), position=(0, 0.05, 0), rotation=(90, 0, 0))
safe_zone.radius = SAFE_ZONE_START

# اللاعب
player = Entity(model="cube", color=color.rgb(55, 110, 255), scale=(0.9, 1.8, 0.7), position=(0, 0.9, 0), collider="box")
Entity(parent=player, model="sphere", color=color.rgb(230, 200, 170), scale=(0.7, 0.6, 0.7), position=(0, 0.75, 0))
weapon = Entity(parent=player, model="cube", color=color.rgb(30, 30, 30), scale=(0.2, 0.18, 0.9), position=(0.4, 0.2, 0.4))
shield_visual = Entity(parent=player, model="sphere", color=color.rgba(70, 205, 255, 90), scale=(1.65, 2.15, 1.65), enabled=False)

player.vy = 0
player.health = MAX_HEALTH
player.score = 0
grounded = True
player.invulnerable = 0
player.shield = 0
player.weapon_index = 0
player.weapon_cooldown = 0

weapons = [
    {"name": "مسدس", "damage": 25, "speed": 28, "fire_rate": 0.25, "ammo": 999, "color": color.rgb(255, 220, 70)},
    {"name": "أوتوماتيك", "damage": 12, "speed": 32, "fire_rate": 0.10, "ammo": 60, "color": color.rgb(80, 210, 255)},
    {"name": "قنبلة", "damage": 60, "speed": 12, "fire_rate": 0.8, "ammo": 6, "color": color.rgb(255, 120, 50)},
]

# العدو، الرصاص، العناصر
enemies = []
bullets = []
pickups = []
state = "menu"

# HUD والواجهة
hud = Text(parent=camera.ui, text="", position=(0.82, 0.43), scale=1.2, origin=(0, 0), background=True, color=color.white)
info_text = Text(parent=camera.ui, text="", position=(0.82, 0.32), scale=0.8, origin=(0, 0), color=color.white)
message_text = Text(parent=camera.ui, text="", position=(0, 0.25), scale=1.5, origin=(0, 0), color=color.yellow)

menu_panel = Entity(parent=camera.ui, model="quad", color=color.rgba(8, 15, 24, 230), scale=(0.80, 0.75), position=(0, 0))
Text(parent=menu_panel, text=ar("Battle Survival 3D"), position=(0, 0.30), scale=1.7, color=color.rgb(255, 220, 120))
Text(parent=menu_panel, text=ar("قاوم الأعداء، ابقَ في المنطقة الآمنة، ثم انتصر!"), position=(0, 0.08), scale=0.9, color=color.white)
Text(parent=menu_panel, text=ar("تحكم: WASD | قفز: Space | إطلاق النار: X أو زر الفأرة | تبديل السلاح: 1/2/3"), position=(0, -0.08), scale=0.72, color=color.cyan)
start_button = Button(parent=menu_panel, text=ar("ابدأ اللعبة"), position=(0, -0.22), scale=(0.30, 0.10), color=color.rgb(42, 128, 72), text_color=color.white)

end_panel = Entity(parent=camera.ui, model="quad", color=color.rgba(8, 15, 24, 240), scale=(0.60, 0.45), position=(0, 0), enabled=False)
end_title = Text(parent=end_panel, text="", position=(0, 0.10), scale=2.0, color=color.yellow)
end_subtitle = Text(parent=end_panel, text=ar("اضغط R لإعادة اللعب"), position=(0, -0.07), scale=0.9, color=color.white)
restart_button = Button(parent=end_panel, text=ar("إعادة اللعب"), position=(0, -0.22), scale=(0.28, 0.10), color=color.rgb(50, 120, 70), text_color=color.white)

# زر التحكم للموبايل
controls = Entity(parent=camera.ui, enabled=False)

def touch_button(label, pos, callback, tint=color.rgba(32, 42, 54, 220)):
    return Button(parent=controls, text=label, position=pos, scale=(0.09, 0.09), color=tint, text_color=color.white, on_click=callback)

# وظائف مساعدة

def set_state(new_state):
    global state
    state = new_state


def update_hud():
    if state != "playing":
        return
    weapon = weapons[player.weapon_index]
    hud.text = ar(f"الصحة: {player.health}   السلاح: {weapon['name']}   الرصاص: {weapon['ammo']}   الدرع: {player.shield}s   النقاط: {player.score}")
    info_text.text = ar(f"المنطقة الآمنة: {safe_zone.radius:.0f}m   الأعداء: {len([e for e in enemies if e.alive])}")


def spawn_enemy():
    x = random.uniform(-30, 30)
    z = random.uniform(-30, 30)
    enemy = Entity(model="cube", color=color.rgb(180, 70, 70), scale=(0.9, 1.8, 0.7), position=(x, 0.9, z), collider="box")
    Entity(parent=enemy, model="sphere", color=color.rgb(200, 120, 120), scale=(0.7, 0.6, 0.7), position=(0, 0.7, 0))
    enemy.hp = 100
    enemy.alive = True
    enemy.speed = random.uniform(1.2, 2.2)
    enemy.damage = 10
    enemies.append(enemy)


def spawn_pickup(kind):
    x = random.uniform(-25, 25)
    z = random.uniform(-25, 25)
    if kind == "shield":
        p = Entity(model="sphere", color=color.rgb(80, 200, 255), scale=0.4, position=(x, 1.1, z))
    else:
        p = Entity(model="sphere", color=color.rgb(255, 210, 40), scale=0.35, position=(x, 1.1, z))
    p.kind = kind
    pickups.append(p)


def switch_weapon(index):
    if 0 <= index < len(weapons):
        player.weapon_index = index


def reset_game():
    for e in enemies:
        destroy(e)
    for b in bullets:
        destroy(b)
    for p in pickups:
        destroy(p)
    enemies.clear()
    bullets.clear()
    pickups.clear()

    player.position = Vec3(0, 0.9, 0)
    player.health = MAX_HEALTH
    player.score = 0
    player.invulnerable = 0
    player.grounded = True
    player.shield = 0
    player.weapon_index = 0
    player.weapon_cooldown = 0
    shield_visual.enabled = False

    for w in weapons:
        if w["name"] == "مسدس":
            w["ammo"] = 999
        elif w["name"] == "أوتوماتيك":
            w["ammo"] = 60
        elif w["name"] == "قنبلة":
            w["ammo"] = 6

    for _ in range(8):
        spawn_enemy()
    for _ in range(4):
        spawn_pickup("shield")
    for _ in range(8):
        spawn_pickup("medkit")

    safe_zone.radius = SAFE_ZONE_START
    safe_zone.scale = (SAFE_ZONE_START * 2, 0.2, SAFE_ZONE_START * 2)

    update_hud()


def start_game():
    reset_game()
    set_state("playing")
    menu_panel.enabled = False
    end_panel.enabled = False
    controls.enabled = True
    message_text.text = ""


def finish_game(win):
    global state
    state = "end"
    end_panel.enabled = True
    if win:
        end_title.text = ar("انتصار!")
        end_title.color = color.rgb(255, 220, 120)
    else:
        end_title.text = ar("أصبت")
        end_title.color = color.rgb(255, 95, 80)
    message_text.text = ""


def fire_weapon():
    if state != "playing":
        return
    weapon = weapons[player.weapon_index]
    if player.weapon_cooldown > 0:
        return
    if weapon["ammo"] <= 0:
        message_text.text = ar("انتهت الذخيرة!")
        return

    direction = player.forward
    bullet = Entity(model="sphere", color=weapon["color"], scale=0.18, position=player.position + Vec3(0, 0.25, 0) + direction * 0.9)
    bullet.velocity = direction * weapon["speed"]
    bullet.damage = weapon["damage"]
    bullet.life = 2.4
    bullets.append(bullet)
    weapon["ammo"] -= 1
    player.weapon_cooldown = weapon["fire_rate"]
    update_hud()


def throw_grenade():
    if state != "playing":
        return
    weapon = weapons[2]
    if weapon["ammo"] <= 0:
        message_text.text = ar("لا يوجد قنابل متبقية!")
        return
    grenade = Entity(model="sphere", color=color.rgb(80, 90, 70), scale=0.35, position=player.position + Vec3(0, 0.6, 0) + player.forward * 0.8)
    grenade.velocity = player.forward * 12 + Vec3(0, 5, 0)
    grenade.damage = 60
    grenade.life = 1.6
    bullets.append(grenade)
    weapon["ammo"] -= 1
    update_hud()


def activate_shield():
    if state != "playing":
        return
    if player.shield > 0:
        return
    player.shield = 6.0
    shield_visual.enabled = True
    message_text.text = ar("الحماية مفعلة لمدة 6 ثوانٍ!")
    update_hud()


def take_damage():
    if state != "playing" or player.invulnerable > 0:
        return
    if player.shield > 0:
        player.shield = max(0, player.shield - 1.0)
        if player.shield <= 0:
            shield_visual.enabled = False
        return
    player.health -= 10
    player.invulnerable = 0.8
    if player.health <= 0:
        player.health = 0
        finish_game(False)


camera.position = player.position + Vec3(0, 6.5, -11)
camera.fov = 78


def update():
    dt = time.dt
    if state != "playing":
        return

    if player.weapon_cooldown > 0:
        player.weapon_cooldown -= dt

    if player.shield > 0:
        player.shield -= dt
        shield_visual.enabled = True
        if player.shield <= 0:
            player.shield = 0
            shield_visual.enabled = False
    else:
        shield_visual.enabled = False

    if player.invulnerable > 0:
        player.invulnerable -= dt

    move = Vec3(0, 0, 0)
    if held_keys['w'] or held_keys['up arrow']:
        move.z += 1
    if held_keys['s'] or held_keys['down arrow']:
        move.z -= 1
    if held_keys['a'] or held_keys['left arrow']:
        move.x -= 1
    if held_keys['d'] or held_keys['right arrow']:
        move.x += 1

    if mouse.left or held_keys['x']:
        fire_weapon()

    if move.length() > 0:
        move = move.normalized() * PLAYER_SPEED * dt
        player.position += move
        player.rotation_y = math.degrees(math.atan2(move.x, move.z))

    if held_keys['space'] and player.grounded:
        player.vy = JUMP_SPEED
        player.grounded = False

    player.vy -= GRAVITY * dt
    player.y += player.vy * dt
    if player.y <= 0.9:
        player.y = 0.9
        player.vy = 0
        player.grounded = True

    player.x = clamp(player.x, -WORLD_SIZE, WORLD_SIZE)
    player.z = clamp(player.z, -WORLD_SIZE, WORLD_SIZE)

    camera.position = lerp(camera.position, player.position + Vec3(0, 6, -11), 0.08)
    camera.look_at(player.position + Vec3(0, 1, 0))

    # المنطقة الآمنة
    safe_zone.radius = max(SAFE_ZONE_MIN, safe_zone.radius - dt * 0.2)
    safe_zone.scale = (safe_zone.radius * 2, 0.2, safe_zone.radius * 2)
    if player.position.length() > safe_zone.radius:
        player.health -= 20 * dt
        message_text.text = ar("أنت خارج المنطقة الآمنة!")
        if player.health <= 0:
            player.health = 0
            finish_game(False)

    # الرصاص
    for b in bullets[:]:
        b.position += b.velocity * dt
        b.life -= dt
        hit_enemy = None
        for e in enemies:
            if e.alive and (b.position - e.position).length() < 1.2:
                hit_enemy = e
                break
        if hit_enemy:
            hit_enemy.hp -= b.damage
            if hit_enemy.hp <= 0:
                hit_enemy.alive = False
                hit_enemy.enabled = False
                player.score += 10
            destroy(b)
            bullets.remove(b)
            continue
        if b.position.length() > 50 or b.life <= 0:
            destroy(b)
            bullets.remove(b)

    # حركة الأعداء
    for e in enemies:
        if not e.alive:
            continue
        dist = (player.position - e.position).length()
        if dist < 25:
            dir_vec = (player.position - e.position).normalized()
            e.position += dir_vec * e.speed * dt
            e.rotation_y = math.degrees(math.atan2(dir_vec.x, dir_vec.z))
        if dist < 1.5:
            take_damage()

    # جمع العناصر
    for p in pickups[:]:
        if (p.position - player.position).length() < 1.5:
            if p.kind == "shield":
                player.shield = max(player.shield, 6.0)
                message_text.text = ar("تم جمع درع حماية")
            else:
                player.health = min(MAX_HEALTH, player.health + 25)
                message_text.text = ar("تم جمع شذرات صحية")
            destroy(p)
            pickups.remove(p)

    if not any(e.alive for e in enemies):
        finish_game(True)

    update_hud()

# إدخال لوحة المفاتيح

def input(key):
    if key == "escape":
        application.quit()
    elif key == "1":
        switch_weapon(0)
    elif key == "2":
        switch_weapon(1)
    elif key == "3":
        switch_weapon(2)
    elif key == "x":
        fire_weapon()
    elif key == "g":
        throw_grenade()
    elif key == "c":
        activate_shield()
    elif key == "r" and state == "end":
        start_game()

# أزرار للموبايل
controls.enabled = True
touch_button("◀", (-0.78, -0.35), lambda: None)
touch_button("▶", (-0.60, -0.35), lambda: None)
touch_button("▲", (-0.69, -0.25), lambda: None)
touch_button("▼", (-0.69, -0.45), lambda: None)
touch_button("FIRE", (0.72, -0.35), fire_weapon, color.rgba(175, 55, 45, 230))
touch_button("SHIELD", (0.88, -0.35), activate_shield, color.rgba(60, 150, 210, 230))

start_button.on_click = start_game
restart_button.on_click = start_game

update_hud()
app.run()
