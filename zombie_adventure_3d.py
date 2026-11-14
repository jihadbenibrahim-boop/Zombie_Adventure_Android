"""Battle Survival 3D — arena survival game with human opponents, no zombies.
Install: python -m pip install ursina
Optional Arabic shaping: python -m pip install arabic-reshaper python-bidi
Controls: WASD/arrows move, Shift sprint, Space jump, X/left mouse shoot,
1-4 select unlocked weapons, R reload, G grenade, C activate shield.
"""
from ursina import *
import random
import math

app = Ursina()
window.title = "ساحة المعركة 3D"
window.borderless = False
window.fps_counter.enabled = True
window.color = color.rgb(45, 65, 82)


def ar(text):
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))
    except ImportError:
        return text

WORLD = 46
MAX_HEALTH = 100
MAX_ARMOR = 100
ENEMY_COUNT = 10
ZONE_START, ZONE_MIN = 39, 8
PLAYER_SPEED, SPRINT_SPEED = 8.5, 13
JUMP_SPEED, GRAVITY = 9.5, 23

# World lighting, terrain, and a few building clusters.
Sky()
AmbientLight(color=color.rgba(150, 155, 175, 255))
sun = DirectionalLight(color=color.rgba(255, 232, 198, 255))
sun.look_at(Vec3(1, -2, -1))
Entity(model="cube", color=color.rgb(78, 123, 75), scale=(120, 1, 120),
       position=(0, -.55, 0), collider="box")
# Distinct terrain patches give the arena more visual variety.
for x, z, tint, size in [(-27, -20, color.rgb(93, 112, 82), 15),
                          (25, -24, color.rgb(112, 104, 79), 17),
                          (-26, 25, color.rgb(76, 113, 90), 18),
                          (27, 24, color.rgb(119, 111, 92), 16)]:
    Entity(model="cube", color=tint, scale=(size, .04, size), position=(x, .02, z))
for x in range(-35, 36, 14):
    for z in range(-35, 36, 14):
        if abs(x) < 13 and abs(z) < 13:
            continue
        Entity(model="cube", color=color.rgb(112, 120, 127), scale=(5, 3.2, 5),
               position=(x, 1.6, z), collider="box")
        Entity(model="cube", color=color.rgb(88, 59, 52), scale=(5.5, .4, 5.5),
               position=(x, 3.4, z))
        for wx in (-1.4, 1.4):
            Entity(model="cube", color=color.rgb(165, 211, 221), scale=(.8, .7, .08),
                   position=(x + wx, 2, z - 2.55))

# Safe area is a flat disc on the ground, shrinking and shifting in stages.
safe_zone = Entity(model="cylinder", color=color.rgba(78, 194, 255, 48),
                   scale=(ZONE_START * 2, .06, ZONE_START * 2), position=(0, .04, 0))
safe_zone.radius = ZONE_START
zone_center = Vec2(0, 0)
zone_timer = 0

# Player and visible shield shell.
player = Entity(model="cube", color=color.rgb(55, 120, 245), scale=(.85, 1.75, .68),
                position=(0, .88, 0), collider="box")
Entity(parent=player, model="sphere", color=color.rgb(231, 193, 157),
       scale=(.66, .57, .66), position=(0, .72, 0))
weapon_model = Entity(parent=player, model="cube", color=color.rgb(35, 38, 42),
                      scale=(.18, .16, .78), position=(.38, .14, .48))
shield_shell = Entity(parent=player, model="sphere", color=color.rgba(70, 205, 255, 72),
                      scale=(1.6, 2.15, 1.6), enabled=False)
player.health, player.armor, player.score = MAX_HEALTH, 0, 0
player.vy, player.grounded, player.invulnerable = 0, True, 0
player.shield_charges, player.shield_time, player.grenades = 0, 0, 3
player.weapon_index = 0

# Weapons are unlocked by collecting their matching crates.
weapon_specs = [
    dict(name="مسدس", damage=28, rate=.28, speed=36, mag=14, reserve=56,
         pellets=1, tint=color.rgb(255, 220, 75)),
    dict(name="بندقية آلية", damage=15, rate=.105, speed=42, mag=32, reserve=128,
         pellets=1, tint=color.rgb(90, 220, 255)),
    dict(name="بندقية صيد", damage=11, rate=.68, speed=34, mag=7, reserve=35,
         pellets=6, tint=color.rgb(255, 150, 75)),
    dict(name="قناصة", damage=80, rate=.9, speed=60, mag=5, reserve=25,
         pellets=1, tint=color.rgb(200, 145, 255)),
]
weapons = []
for i, spec in enumerate(weapon_specs):
    weapons.append({**spec, "ammo": spec["mag"] if i == 0 else 0,
                    "reserve_ammo": spec["reserve"] if i == 0 else 0,
                    "unlocked": i == 0, "cooldown": 0, "reload": 0})

# Actors, projectiles, loot, and temporary effects.
enemies, bullets, pickups, grenades, effects = [], [], [], [], []
state = "menu"
notice_timer = 0
mobile_move, mobile_move_timer, mobile_jump = Vec3(0, 0, 0), 0, False

# Bright, larger Arabic HUD and start/end screens.
hud_panel = Entity(parent=camera.ui, model="quad", color=color.rgba(10, 28, 42, 220),
                   scale=(1.84, .19), position=(0, .445))
hud = Text(parent=camera.ui, text="", origin=(0, 0), position=(0, .445),
           scale=.88, color=color.white)
help_hud = Text(parent=camera.ui,
    text=ar("حركة WASD | ركض Shift | قفز Space | إطلاق X/الفأرة | سلاح 1-4 | تلقيم R | قنبلة G | درع C"),
    origin=(0, 0), position=(0, .335), scale=.66, color=color.rgb(235, 245, 255))
notice = Text(parent=camera.ui, text="", origin=(0, 0), position=(0, .25),
              scale=1.15, color=color.yellow)
menu = Entity(parent=camera.ui, model="quad", color=color.rgba(8, 18, 30, 240),
              scale=(.9, .82), position=(0, 0))
Text(parent=menu, text=ar("ساحة المعركة — البقاء 3D"), origin=(0, 0), position=(0, .29),
     scale=1.55, color=color.rgb(255, 222, 130))
Text(parent=menu, text=ar("شخصية بشرية، منافسون أذكياء، غنائم، قنابل ومنطقة آمنة متقلصة."),
     origin=(0, 0), position=(0, .12), scale=.9, color=color.white)
Text(parent=menu, text=ar("اجمع صناديق الأسلحة والذخيرة والدرع، وكن آخر مقاتل صامد."),
     origin=(0, 0), position=(0, .015), scale=.82, color=color.rgb(165, 225, 250))
end_panel = Entity(parent=camera.ui, model="quad", color=color.rgba(8, 18, 30, 242),
                   scale=(.68, .5), position=(0, 0), enabled=False)
end_title = Text(parent=end_panel, text="", origin=(0, 0), position=(0, .12),
                 scale=1.8, color=color.yellow)
Text(parent=end_panel, text=ar("اضغط R أو زر إعادة المباراة"), origin=(0, 0),
     position=(0, -.06), scale=.85, color=color.white)
controls = Entity(parent=camera.ui, enabled=False)


def show_notice(text, duration=2.2):
    global notice_timer
    notice.text = ar(text)
    notice_timer = duration


def living_enemies():
    return [e for e in enemies if e.alive]


def update_hud():
    if not hasattr(player, "health"):
        return
    w = weapons[player.weapon_index]
    hud.text = ar(f"الصحة {max(0, int(player.health))} | الدرع {int(player.armor)} | السلاح {w['name']} {w['ammo']}/{w['reserve_ammo']} | قنابل {player.grenades} | نقاط {player.score} | الخصوم {len(living_enemies())} | المنطقة {safe_zone.radius:.0f}")


def spawn_enemy():
    for _ in range(25):
        pos = Vec3(random.uniform(-WORLD + 3, WORLD - 3), .9,
                   random.uniform(-WORLD + 3, WORLD - 3))
        if (pos - player.position).length() > 18:
            break
    enemy = Entity(model="cube", color=color.rgb(175, 69, 75), scale=(.85, 1.75, .68),
                   position=pos, collider="box")
    Entity(parent=enemy, model="sphere", color=color.rgb(216, 163, 130),
           scale=(.66, .56, .66), position=(0, .72, 0))
    Entity(parent=enemy, model="cube", color=color.rgb(35, 38, 44),
           scale=(.15, .15, .62), position=(.32, .12, .43))
    enemy.hp = 100
    enemy.alive = True
    enemy.speed = random.uniform(2.5, 3.8)
    enemy.attack_cooldown = random.uniform(.6, 1.8)
    enemy.ai_style = random.choice(("push", "flank", "keep_distance"))
    enemy.strafe_sign = random.choice((-1, 1))
    enemy.strafe_timer = random.uniform(1, 2.5)
    enemy.hit_flash = 0
    enemies.append(enemy)


def spawn_pickup(kind=None, position=None):
    if position is None:
        position = Vec3(random.uniform(-32, 32), .7, random.uniform(-32, 32))
    if kind is None:
        kind = random.choice(("weapon_1", "weapon_2", "weapon_3", "ammo", "medkit", "armor", "shield", "grenade"))
    tints = {"weapon_1": color.cyan, "weapon_2": color.orange,
             "weapon_3": color.rgb(205, 145, 255), "ammo": color.yellow,
             "medkit": color.lime, "armor": color.azure,
             "shield": color.rgb(80, 190, 255), "grenade": color.rgb(105, 125, 75)}
    item = Entity(model="cube" if kind.startswith("weapon") else "sphere",
                  color=tints[kind], scale=(.72, .5, .72) if kind.startswith("weapon") else .52,
                  position=position)
    item.kind = kind
    pickups.append(item)


def reset_game():
    global zone_timer, zone_center, mobile_move_timer, mobile_jump
    for group in (enemies, bullets, pickups, grenades, effects):
        for obj in group:
            destroy(obj)
        group.clear()
    player.position, player.rotation_y = Vec3(0, .9, 0), 0
    player.health, player.armor, player.score = MAX_HEALTH, 0, 0
    player.vy, player.grounded, player.invulnerable = 0, True, 0
    player.shield_charges, player.shield_time, player.grenades = 0, 0, 3
    shield_shell.enabled = False
    player.weapon_index = 0
    for i, w in enumerate(weapons):
        w["unlocked"] = i == 0
        w["ammo"] = w["mag"] if i == 0 else 0
        w["reserve_ammo"] = w["reserve"] if i == 0 else 0
        w["cooldown"] = w["reload"] = 0
    zone_center = Vec2(0, 0)
    safe_zone.radius = ZONE_START
    safe_zone.position = (0, .04, 0)
    safe_zone.scale = (ZONE_START * 2, .06, ZONE_START * 2)
    zone_timer, mobile_move_timer, mobile_jump = 0, 0, False
    for _ in range(ENEMY_COUNT):
        spawn_enemy()
    for kind in ("weapon_1", "weapon_2", "weapon_3", "ammo", "ammo", "medkit", "armor", "shield", "grenade", "grenade"):
        spawn_pickup(kind)
    update_hud()


def start_game():
    global state
    reset_game()
    state = "playing"
    menu.enabled = False
    end_panel.enabled = False
    controls.enabled = True
    show_notice("ابدأ بالبحث عن صناديق الغنائم", 3)


def end_game(won):
    global state
    if state != "playing":
        return
    state = "end"
    controls.enabled = False
    end_panel.enabled = True
    end_title.text = ar("فزت — أنت آخر مقاتل!" if won else "انتهت المباراة")
    end_title.color = color.yellow if won else color.rgb(255, 90, 80)


def select_weapon(index):
    if not 0 <= index < len(weapons):
        return
    if not weapons[index]["unlocked"]:
        show_notice("هذا السلاح يُفتح عند جمع صندوقه")
        return
    player.weapon_index = index
    weapon_model.color = weapons[index]["tint"]
    update_hud()


def reload_weapon():
    w = weapons[player.weapon_index]
    if w["reload"] <= 0 and w["ammo"] < w["mag"] and w["reserve_ammo"] > 0:
        w["reload"] = 1.0 if player.weapon_index != 2 else 1.45
        show_notice("جارٍ إعادة التلقيم…", 1.4)


def fire_weapon():
    if state != "playing":
        return
    w = weapons[player.weapon_index]
    if w["cooldown"] > 0 or w["reload"] > 0:
        return
    if w["ammo"] <= 0:
        reload_weapon()
        return
    for _ in range(w["pellets"]):
        aim = (player.forward + Vec3(random.uniform(-.035, .035), random.uniform(-.02, .02), random.uniform(-.035, .035))).normalized()
        shot = Entity(model="sphere", color=w["tint"], scale=.18,
                      position=player.position + Vec3(0, .25, 0) + aim * .9)
        shot.velocity, shot.damage, shot.life, shot.owner = aim * w["speed"], w["damage"], 1.8, "player"
        bullets.append(shot)
    w["ammo"] -= 1
    w["cooldown"] = w["rate"]
    update_hud()


def throw_grenade():
    if state != "playing" or player.grenades <= 0:
        show_notice("لا توجد قنابل متبقية")
        return
    g = Entity(model="sphere", color=color.rgb(76, 94, 60), scale=.38,
               position=player.position + Vec3(0, .5, 0) + player.forward * .9)
    g.velocity, g.fuse = player.forward * 11 + Vec3(0, 6, 0), 1.15
    grenades.append(g)
    player.grenades -= 1
    update_hud()


def detonate(g):
    blast = Entity(model="sphere", color=color.orange, scale=.5, position=g.position)
    blast.life = .32
    effects.append(blast)
    for enemy in living_enemies():
        distance = (enemy.position - g.position).length()
        if distance < 6.5:
            enemy.hp -= max(12, 105 - distance * 12)
            if enemy.hp <= 0:
                enemy.alive, enemy.enabled = False, False
                player.score += 10
    destroy(g)
    grenades.remove(g)


def damage_player(amount):
    if state != "playing" or player.invulnerable > 0:
        return
    if player.shield_time > 0:
        return
    absorbed = min(player.armor, amount * .65)
    player.armor -= absorbed
    player.health -= amount - absorbed
    player.invulnerable = .45
    if player.health <= 0:
        player.health = 0
        end_game(False)


def collect(item):
    kind = item.kind
    if kind.startswith("weapon_"):
        index = int(kind.split("_")[1])
        w = weapons[index]
        if not w["unlocked"]:
            w["unlocked"] = True
            w["ammo"], w["reserve_ammo"] = w["mag"], w["reserve"]
            select_weapon(index)
            show_notice(f"تم جمع {w['name']} وفتحه")
        else:
            w["reserve_ammo"] += w["mag"]
            show_notice(f"ذخيرة إضافية: {w['name']}")
    elif kind == "ammo":
        for w in weapons:
            if w["unlocked"]:
                w["reserve_ammo"] += 24
        show_notice("تم جمع ذخيرة")
    elif kind == "medkit":
        player.health = min(MAX_HEALTH, player.health + 30)
        show_notice("تم استرجاع الصحة")
    elif kind == "armor":
        player.armor = min(MAX_ARMOR, player.armor + 45)
        show_notice("تم جمع الدرع الواقي")
    elif kind == "shield":
        player.shield_charges = min(3, player.shield_charges + 1)
        show_notice("شحنة حماية جديدة — اضغط C")
    elif kind == "grenade":
        player.grenades = min(8, player.grenades + 2)
        show_notice("تم جمع قنابل")
    destroy(item)
    pickups.remove(item)
    update_hud()


def enemy_fire(enemy, direction):
    shot = Entity(model="sphere", color=color.rgb(255, 95, 78), scale=.2,
                  position=enemy.position + Vec3(0, .25, 0) + direction * .8)
    shot.velocity, shot.damage, shot.life, shot.owner = direction * 20, 9, 2.2, "enemy"
    bullets.append(shot)


def enemy_ai(enemy, dt):
    if not enemy.alive:
        return
    delta = player.position - enemy.position
    flat = Vec3(delta.x, 0, delta.z)
    distance = flat.length()
    if distance > 34 or distance < .001:
        return
    toward = flat.normalized()
    enemy.rotation_y = math.degrees(math.atan2(toward.x, toward.z))
    # Opponents vary tactics: rush, strafe/flank, or keep range and fire.
    if enemy.ai_style == "push":
        if distance > 2.1:
            enemy.position += toward * enemy.speed * dt
    elif enemy.ai_style == "flank":
        enemy.strafe_timer -= dt
        if enemy.strafe_timer <= 0:
            enemy.strafe_sign *= -1
            enemy.strafe_timer = random.uniform(.8, 2.2)
        side = Vec3(toward.z, 0, -toward.x) * enemy.strafe_sign
        move = toward * (.6 if distance > 9 else -.25) + side * .9
        enemy.position += move.normalized() * enemy.speed * dt
    else:
        if distance > 13:
            enemy.position += toward * enemy.speed * .7 * dt
        elif distance < 7:
            enemy.position -= toward * enemy.speed * .65 * dt
    enemy.x = clamp(enemy.x, -WORLD + 2, WORLD - 2)
    enemy.z = clamp(enemy.z, -WORLD + 2, WORLD - 2)
    enemy.attack_cooldown -= dt
    if distance < 27 and enemy.attack_cooldown <= 0:
        aim = (player.position + Vec3(0, .25, 0) - enemy.position).normalized()
        enemy_fire(enemy, aim)
        enemy.attack_cooldown = random.uniform(.9, 1.65)
    if distance < 1.55:
        damage_player(12)


def move_touch(direction):
    global mobile_move, mobile_move_timer
    mobile_move, mobile_move_timer = direction, .22


def jump_touch():
    global mobile_jump
    mobile_jump = True


def add_button(label, pos, callback, tint=color.rgba(28, 48, 65, 225)):
    return Button(parent=controls, text=label, position=pos, scale=(.085, .085),
                  color=tint, text_color=color.white, on_click=callback)


def update():
    global zone_timer, zone_center, mobile_move_timer, mobile_jump, notice_timer
    dt = time.dt
    if state != "playing":
        return
    notice_timer = max(0, notice_timer - dt)
    if notice_timer == 0:
        notice.text = ""

    for w in weapons:
        w["cooldown"] = max(0, w["cooldown"] - dt)
        if w["reload"] > 0:
            w["reload"] -= dt
            if w["reload"] <= 0:
                loaded = min(w["mag"] - w["ammo"], w["reserve_ammo"])
                w["ammo"] += loaded
                w["reserve_ammo"] -= loaded
                w["reload"] = 0
                show_notice("اكتمل التلقيم", 1)

    player.invulnerable = max(0, player.invulnerable - dt)
    if player.shield_time > 0:
        player.shield_time = max(0, player.shield_time - dt)
        shield_shell.enabled = True
        if player.shield_time == 0:
            shield_shell.enabled = False
            show_notice("انتهت الحماية")
    else:
        shield_shell.enabled = False

    mx = held_keys["d"] + held_keys["right arrow"] - held_keys["a"] - held_keys["left arrow"]
    mz = held_keys["w"] + held_keys["up arrow"] - held_keys["s"] - held_keys["down arrow"]
    if mobile_move_timer > 0:
        mx += mobile_move.x
        mz += mobile_move.z
        mobile_move_timer = max(0, mobile_move_timer - dt)
    motion = Vec3(mx, 0, mz)
    if motion.length() > 0:
        motion = motion.normalized()
        speed = SPRINT_SPEED if held_keys["shift"] else PLAYER_SPEED
        player.position += motion * speed * dt
        player.rotation_y = math.degrees(math.atan2(motion.x, motion.z))
    if (held_keys["space"] or mobile_jump) and player.grounded:
        player.vy, player.grounded = JUMP_SPEED, False
    mobile_jump = False
    player.vy -= GRAVITY * dt
    player.y += player.vy * dt
    if player.y <= .9:
        player.y, player.vy, player.grounded = .9, 0, True
    player.x = clamp(player.x, -WORLD, WORLD)
    player.z = clamp(player.z, -WORLD, WORLD)
    camera.position = lerp(camera.position, player.position + Vec3(0, 6.5, -11), min(1, dt * 6))
    camera.look_at(player.position + Vec3(0, 1, 0))
    if held_keys["x"] or held_keys["left mouse"]:
        fire_weapon()

    # Shrink and relocate the zone periodically; outside damage is gradual.
    zone_timer += dt
    if zone_timer > 10 and safe_zone.radius > ZONE_MIN:
        old = safe_zone.radius
        safe_zone.radius = max(ZONE_MIN, safe_zone.radius - dt * .22)
        safe_zone.scale = (safe_zone.radius * 2, .06, safe_zone.radius * 2)
        if int(zone_timer) % 18 == 0 and old > ZONE_MIN + 2:
            zone_center = Vec2(random.uniform(-8, 8), random.uniform(-8, 8))
            safe_zone.x, safe_zone.z = zone_center.x, zone_center.y
    if Vec2(player.x - zone_center.x, player.z - zone_center.y).length() > safe_zone.radius:
        damage_player(12 * dt)
        show_notice("تحذير: أنت خارج المنطقة الآمنة!", .5)

    for shot in bullets[:]:
        shot.position += shot.velocity * dt
        shot.life -= dt
        hit = False
        if shot.owner == "player":
            target = next((e for e in living_enemies() if (shot.position - e.position).length() < 1.1), None)
            if target:
                target.hp -= shot.damage
                # Non-graphic hit sparkle instead of gore.
                spark = Entity(model="sphere", color=color.yellow, scale=.28, position=shot.position)
                spark.life = .12
                effects.append(spark)
                if target.hp <= 0:
                    target.alive, target.enabled = False, False
                    player.score += 10
                    if random.random() < .4:
                        spawn_pickup(random.choice(("ammo", "medkit", "armor", "shield", "grenade")),
                                     Vec3(target.x, .7, target.z))
                hit = True
        elif (shot.position - player.position).length() < 1:
            damage_player(shot.damage)
            hit = True
        if hit or shot.life <= 0 or abs(shot.x) > WORLD + 5 or abs(shot.z) > WORLD + 5:
            destroy(shot)
            bullets.remove(shot)

    for enemy in enemies:
        enemy_ai(enemy, dt)
    for g in grenades[:]:
        g.position += g.velocity * dt
        g.velocity.y -= GRAVITY * dt
        if g.y < .25:
            g.y = .25
            g.velocity.y = abs(g.velocity.y) * .32
            g.velocity.x *= .75
            g.velocity.z *= .75
        g.fuse -= dt
        if g.fuse <= 0:
            blast = Entity(model="sphere", color=color.orange, scale=.5, position=g.position)
            blast.life = .3
            effects.append(blast)
            for e in living_enemies():
                dist = (e.position - g.position).length()
                if dist < 6.5:
                    e.hp -= max(12, 105 - dist * 12)
                    if e.hp <= 0:
                        e.alive, e.enabled = False, False
                        player.score += 10
            destroy(g)
            grenades.remove(g)
    for effect in effects[:]:
        effect.life -= dt
        effect.scale += Vec3(12, 12, 12) * dt
        if effect.life <= 0:
            destroy(effect)
            effects.remove(effect)
    for item in pickups[:]:
        item.rotation_y += 100 * dt
        if (item.position - player.position).length() < 1.45:
            collect(item)
    if not living_enemies():
        end_game(True)
    update_hud()


def input(key):
    if key == "escape":
        application.quit()
    elif key == "left mouse down":
        fire_weapon()
    elif key in ("1", "2", "3", "4"):
        select_weapon(int(key) - 1)
    elif key == "r":
        start_game() if state == "end" else reload_weapon()
    elif key == "g":
        throw_grenade()
    elif key == "c" and state == "playing" and player.shield_charges > 0 and player.shield_time <= 0:
        player.shield_charges -= 1
        player.shield_time = 6
        player.invulnerable = max(player.invulnerable, 6)
        shield_shell.enabled = True
        show_notice("الدرع مفعل لمدة 6 ثوانٍ")
        update_hud()


Button(parent=menu, text=ar("ابدأ المباراة"), position=(0, -.17), scale=(.31, .1),
       color=color.rgb(42, 128, 72), text_color=color.white, on_click=start_game)
Button(parent=end_panel, text=ar("إعادة المباراة"), position=(0, -.18), scale=(.3, .1),
       color=color.rgb(50, 120, 70), text_color=color.white, on_click=start_game)
add_button("◀", (-.78, -.35), lambda: move_touch(Vec3(-1, 0, 0)))
add_button("▶", (-.60, -.35), lambda: move_touch(Vec3(1, 0, 0)))
add_button("▲", (-.69, -.25), lambda: move_touch(Vec3(0, 0, 1)))
add_button("▼", (-.69, -.45), lambda: move_touch(Vec3(0, 0, -1)))
add_button(ar("قفز"), (.55, -.35), jump_touch, color.rgba(45, 90, 180, 230))
add_button(ar("إطلاق"), (.68, -.35), fire_weapon, color.rgba(175, 55, 45, 230))
add_button(ar("درع"), (.81, -.35), lambda: input("c"), color.rgba(40, 145, 190, 230))
add_button(ar("قنبلة"), (.93, -.35), throw_grenade, color.rgba(160, 95, 25, 230))

camera.position = player.position + Vec3(0, 6.5, -11)
camera.fov = 78
update_hud()
app.run()
