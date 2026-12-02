#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AKbackroom 建模与贴图大改 + 关键 bug 修复（幂等脚本）
- 修复致命未定义变量崩溃（floorBGeo / ringBGeo / ringBBGeo / floorBBGeo 等）
- 修复 TextureFactory 共享画布导致的贴图互相覆盖 bug
- 修复大量 "B 插入" 标识符损坏（posBBition->position 等）
- 新增程序化贴图（护墙板 / 混凝土）
- 将 SceneBuilder._buildRoom / _buildCorridor 从裸平面升级为带柱式/护墙板/吊顶梁/管线的建筑结构
运行两次应得到完全相同的结果（幂等）。
"""
import sys, hashlib

PATH = 'index.html'
MARKER = '/* ==== BACKROOMS MODELING OVERHAUL v1 (idempotent) ==== */'

def read():
    with open(PATH, 'r', encoding='utf-8') as f:
        return f.read()

def write(s):
    with open(PATH, 'w', encoding='utf-8') as f:
        f.write(s)

# ---------------------------------------------------------------------------
# 新增程序化贴图 JS（插入到 TextureFactory 末尾）
# ---------------------------------------------------------------------------
NEW_TEXTURES = '''  wallPanelTexture() {
    const size = 512;
    const c = this._getCanvas(size); const ctx = this._ctx;
    ctx.fillStyle = '#5a4a30'; ctx.fillRect(0, 0, size, size);
    ctx.strokeStyle = 'rgba(28,18,8,0.65)'; ctx.lineWidth = 6;
    ctx.strokeRect(16, 16, size - 32, size - 32);
    ctx.strokeRect(34, 34, size - 68, size - 68);
    for (let i = 0; i < 42; i++) {
      const y = Math.random() * size;
      const r = 60 + Math.random() * 30, g = 42 + Math.random() * 20, b = 18 + Math.random() * 12;
      ctx.strokeStyle = 'rgba(' + r + ',' + g + ',' + b + ',0.35)';
      ctx.lineWidth = 1 + Math.random() * 2;
      ctx.beginPath(); ctx.moveTo(0, y);
      ctx.bezierCurveTo(size * 0.3, y + (Math.random() - 0.5) * 8, size * 0.6, y + (Math.random() - 0.5) * 8, size, y + (Math.random() - 0.5) * 6);
      ctx.stroke();
    }
    for (let i = 0; i < 9; i++) {
      const x = Math.random() * size, y = Math.random() * size, rr = 10 + Math.random() * 26;
      const grad = ctx.createRadialGradient(x, y, 0, x, y, rr);
      grad.addColorStop(0, 'rgba(20,12,5,0.45)'); grad.addColorStop(1, 'rgba(20,12,5,0)');
      ctx.fillStyle = grad; ctx.beginPath(); ctx.arc(x, y, rr, 0, Math.PI * 2); ctx.fill();
    }
    const normalTex = this._generateNormalMap(ctx, size);
    const roughTex = this._generateRoughnessMap(ctx, size, 0.7);
    const tex = this._toTexture(); tex.repeat.set(2, 1);
    normalTex.repeat.set(2, 1); roughTex.repeat.set(2, 1);
    tex.userData = { normalMap: normalTex, roughnessMap: roughTex };
    return tex;
  },
  concreteTexture() {
    const size = 512;
    const c = this._getCanvas(size); const ctx = this._ctx;
    ctx.fillStyle = '#6a6a6a'; ctx.fillRect(0, 0, size, size);
    for (let i = 0; i < 5000; i++) {
      const x = Math.random() * size, y = Math.random() * size, v = (Math.random() - 0.5) * 40;
      const g = Math.max(0, Math.min(255, 106 + v));
      ctx.fillStyle = 'rgb(' + g + ',' + g + ',' + g + ')'; ctx.fillRect(x, y, 2, 2);
    }
    ctx.strokeStyle = 'rgba(20,20,20,0.4)'; ctx.lineWidth = 1;
    for (let i = 0; i < 12; i++) {
      ctx.beginPath(); let x = Math.random() * size, y = Math.random() * size; ctx.moveTo(x, y);
      for (let j = 0; j < 5; j++) { x += (Math.random() - 0.5) * 70; y += (Math.random() - 0.5) * 70; ctx.lineTo(x, y); }
      ctx.stroke();
    }
    const normalTex = this._generateNormalMap(ctx, size);
    const roughTex = this._generateRoughnessMap(ctx, size, 0.85);
    const tex = this._toTexture(); tex.repeat.set(2, 2);
    normalTex.repeat.set(2, 2); roughTex.repeat.set(2, 2);
    tex.userData = { normalMap: normalTex, roughnessMap: roughTex };
    return tex;
  }
'''

# ---------------------------------------------------------------------------
# 升级后的 SceneBuilder._buildRoom（建筑结构细节）
# ---------------------------------------------------------------------------
NEW_BUILD_ROOM = '''  _buildRoom(room, matWall, matFloor, matCeil, cfg) {
    const hw = room.width / 2, hd = room.depth / 2;
    const floorGeo = new THREE.PlaneGeometry(room.width, room.depth);
    const floor = new THREE.Mesh(floorGeo, matFloor);
    floor.rotation.x = -Math.PI / 2; floor.position.set(room.x, 0, room.z);
    floor.receiveShadow = true; floor.castShadow = true; Game.scene.add(floor);
    const ceil = new THREE.Mesh(floorGeo, matCeil);
    ceil.rotation.x = Math.PI / 2; ceil.position.set(room.x, 3, room.z);
    ceil.receiveShadow = true; Game.scene.add(ceil);
    const wallNGeo = new THREE.PlaneGeometry(room.width, 3);
    const wallN = new THREE.Mesh(wallNGeo, matWall); wallN.position.set(room.x, 1.5, room.z - hd); wallN.receiveShadow = true; wallN.castShadow = true; Game.scene.add(wallN);
    const wallS = new THREE.Mesh(wallNGeo, matWall); wallS.position.set(room.x, 1.5, room.z + hd); wallS.rotation.y = Math.PI; wallS.receiveShadow = true; wallS.castShadow = true; Game.scene.add(wallS);
    const wallEGeo = new THREE.PlaneGeometry(room.depth, 3);
    const wallE = new THREE.Mesh(wallEGeo, matWall); wallE.position.set(room.x + hw, 1.5, room.z); wallE.rotation.y = -Math.PI/2; wallE.receiveShadow = true; wallE.castShadow = true; Game.scene.add(wallE);
    const wallW = new THREE.Mesh(wallEGeo, matWall); wallW.position.set(room.x - hw, 1.5, room.z); wallW.rotation.y = Math.PI/2; wallW.receiveShadow = true; wallW.castShadow = true; Game.scene.add(wallW);
    if (room.type === 'safe') {
      const ringGeo = new THREE.RingGeometry(1, 1.4, 32);
      const ringMat = new THREE.MeshBasicMaterial({ color: 0x00ff00, side: THREE.DoubleSide, transparent: true, opacity: 0.6 });
      const ring = new THREE.Mesh(ringGeo, ringMat);
      ring.rotation.x = -Math.PI / 2; ring.position.set(room.x, 0.02, room.z);
      Game.scene.add(ring);
      const safeLight = new THREE.PointLight(0x00ff44, 0.5, 10);
      safeLight.position.set(room.x, 2.5, room.z); Game.scene.add(safeLight);
      const crossMat = new THREE.MeshBasicMaterial({ color: 0x00ff00, transparent: true, opacity: 0.4 });
      const crossV = new THREE.Mesh(new THREE.PlaneGeometry(0.2, 0.6), crossMat);
      crossV.rotation.x = -Math.PI/2; crossV.position.set(room.x, 0.03, room.z); Game.scene.add(crossV);
      const crossH = new THREE.Mesh(new THREE.PlaneGeometry(0.6, 0.2), crossMat);
      crossH.rotation.x = -Math.PI/2; crossH.position.set(room.x, 0.03, room.z); Game.scene.add(crossH);
    } else if (room.type === 'treasure') {
      const glow = new THREE.PointLight(0x00ffff, 0.6, 10);
      glow.position.set(room.x, 2, room.z); Game.scene.add(glow);
      const beamGeo = new THREE.CylinderGeometry(0.8, 0.3, 3, 16, 1, true);
      const beamMat = new THREE.MeshBasicMaterial({ color: 0x00ffff, transparent: true, opacity: 0.08, side: THREE.DoubleSide });
      const beam = new THREE.Mesh(beamGeo, beamMat);
      beam.position.set(room.x, 1.5, room.z); Game.scene.add(beam);
      for (let i = 0; i < 5; i++) {
        const spark = new THREE.Mesh(new THREE.SphereGeometry(0.03, 8, 6), new THREE.MeshBasicMaterial({ color: 0x00ffff }));
        spark.position.set(room.x + (Math.random()-0.5)*1.5, 0.5 + Math.random()*2, room.z + (Math.random()-0.5)*1.5);
        Game.scene.add(spark);
      }
    } else if (room.type === 'spawn') {
      const ringGeo = new THREE.RingGeometry(0.8, 1.2, 32);
      const ringMat = new THREE.MeshBasicMaterial({ color: 0x4488ff, side: THREE.DoubleSide, transparent: true, opacity: 0.6 });
      const ring = new THREE.Mesh(ringGeo, ringMat);
      ring.rotation.x = -Math.PI / 2; ring.position.set(room.x, 0.02, room.z);
      Game.scene.add(ring);
      const spawnLight = new THREE.PointLight(0x4488ff, 0.4, 8);
      spawnLight.position.set(room.x, 2.5, room.z); Game.scene.add(spawnLight);
    }
    // ==== 建筑结构细节：护墙板 / 踢脚线 / 顶角线 / 立柱 / 吊顶梁 / 天花管线 ====
    const matTrim = new THREE.MeshStandardMaterial({ color: 0x2a2a2a, roughness: 0.5, metalness: 0.3 });
    let matColumn = new THREE.MeshStandardMaterial({ color: 0x555555, roughness: 0.4, metalness: 0.7 });
    let matPanel = new THREE.MeshStandardMaterial({ color: 0x5a4a30, roughness: 0.7, metalness: 0.1 });
    try {
      const metalTex = TextureFactory.metalTexture();
      matColumn = new THREE.MeshStandardMaterial({ map: metalTex, normalMap: metalTex.userData && metalTex.userData.normalMap, roughnessMap: metalTex.userData && metalTex.userData.roughnessMap, roughness: 0.4, metalness: 0.7 });
    } catch (e) {}
    try {
      const panelTex = TextureFactory.wallPanelTexture();
      matPanel = new THREE.MeshStandardMaterial({ map: panelTex, normalMap: panelTex.userData && panelTex.userData.normalMap, roughnessMap: panelTex.userData && panelTex.userData.roughnessMap, roughness: 0.7, metalness: 0.1 });
    } catch (e) {}
    const bbN = new THREE.Mesh(new THREE.BoxGeometry(room.width, 0.15, 0.04), matTrim);
    bbN.position.set(room.x, 0.075, room.z - hd); Game.scene.add(bbN);
    const bbS = new THREE.Mesh(new THREE.BoxGeometry(room.width, 0.15, 0.04), matTrim);
    bbS.position.set(room.x, 0.075, room.z + hd); Game.scene.add(bbS);
    const bbE = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.15, room.depth), matTrim);
    bbE.position.set(room.x + hw, 0.075, room.z); Game.scene.add(bbE);
    const bbW = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.15, room.depth), matTrim);
    bbW.position.set(room.x - hw, 0.075, room.z); Game.scene.add(bbW);
    const panelH = 1.0, panelY = 0.5;
    const pN = new THREE.Mesh(new THREE.BoxGeometry(room.width, panelH, 0.06), matPanel);
    pN.position.set(room.x, panelY, room.z - hd + 0.03); Game.scene.add(pN);
    const pS = new THREE.Mesh(new THREE.BoxGeometry(room.width, panelH, 0.06), matPanel);
    pS.position.set(room.x, panelY, room.z + hd - 0.03); Game.scene.add(pS);
    const pE = new THREE.Mesh(new THREE.BoxGeometry(0.06, panelH, room.depth), matPanel);
    pE.position.set(room.x + hw - 0.03, panelY, room.z); Game.scene.add(pE);
    const pW = new THREE.Mesh(new THREE.BoxGeometry(0.06, panelH, room.depth), matPanel);
    pW.position.set(room.x - hw + 0.03, panelY, room.z); Game.scene.add(pW);
    const cmN = new THREE.Mesh(new THREE.BoxGeometry(room.width, 0.1, 0.04), matTrim);
    cmN.position.set(room.x, 2.9, room.z - hd); Game.scene.add(cmN);
    const cmS = new THREE.Mesh(new THREE.BoxGeometry(room.width, 0.1, 0.04), matTrim);
    cmS.position.set(room.x, 2.9, room.z + hd); Game.scene.add(cmS);
    const cmE = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.1, room.depth), matTrim);
    cmE.position.set(room.x + hw, 2.9, room.z); Game.scene.add(cmE);
    const cmW = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.1, room.depth), matTrim);
    cmW.position.set(room.x - hw, 2.9, room.z); Game.scene.add(cmW);
    const colGeo = new THREE.BoxGeometry(0.25, 3, 0.25);
    const corners = [[-hw, -hd], [hw, -hd], [-hw, hd], [hw, hd]];
    for (let k = 0; k < corners.length; k++) {
      const cx = corners[k][0], cz = corners[k][1];
      const col = new THREE.Mesh(colGeo, matColumn);
      col.position.set(room.x + cx, 1.5, room.z + cz);
      col.castShadow = true; col.receiveShadow = true; Game.scene.add(col);
      const cap = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.12, 0.32), matTrim);
      cap.position.set(room.x + cx, 2.82, room.z + cz); Game.scene.add(cap);
      const base = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.12, 0.32), matTrim);
      base.position.set(room.x + cx, 0.06, room.z + cz); Game.scene.add(base);
    }
    const beamX = new THREE.Mesh(new THREE.BoxGeometry(room.width, 0.15, 0.3), matColumn);
    beamX.position.set(room.x, 2.9, room.z); beamX.receiveShadow = true; Game.scene.add(beamX);
    const beamZ = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.15, room.depth), matColumn);
    beamZ.position.set(room.x, 2.9, room.z); beamZ.receiveShadow = true; Game.scene.add(beamZ);
    if (Math.random() < 0.5) {
      const pipeLen = room.width * 0.8;
      const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, pipeLen, 12), matColumn);
      pipe.rotation.z = Math.PI / 2;
      pipe.position.set(room.x, 2.7, room.z + hd * 0.5);
      pipe.castShadow = true; Game.scene.add(pipe);
      const joint = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.22, 0.22), matColumn);
      joint.position.set(room.x, 2.7, room.z + hd * 0.5); Game.scene.add(joint);
    }
  },
'''

# ---------------------------------------------------------------------------
# 升级后的 SceneBuilder._buildCorridor（踢脚线 + 天花管线）
# ---------------------------------------------------------------------------
NEW_BUILD_CORRIDOR = '''  _buildCorridor(corr, matWall, matFloor, matCeil, cfg) {
    const matTrim = new THREE.MeshStandardMaterial({ color: 0x2a2a2a, roughness: 0.5, metalness: 0.3 });
    for (let seg of corr.segments) {
      const cx = (seg.x1 + seg.x2) / 2, cz = (seg.z1 + seg.z2) / 2;
      const dx = Math.max(Math.abs(seg.x2 - seg.x1), 1), dz = Math.max(Math.abs(seg.z2 - seg.z1), 1);
      const w = seg.w || 2.5;
      const floorW = dx > dz ? dx + 1 : w;
      const floorD = dx > dz ? w : dz + 1;
      const floorGeo = new THREE.PlaneGeometry(floorW, floorD);
      const floor = new THREE.Mesh(floorGeo, matFloor);
      floor.rotation.x = -Math.PI / 2; floor.position.set(cx, 0, cz);
      floor.receiveShadow=true; floor.castShadow=true; Game.scene.add(floor);
      const ceil = new THREE.Mesh(floorGeo, matCeil);
      ceil.rotation.x = Math.PI / 2; ceil.position.set(cx, 3, cz);
      ceil.receiveShadow=true; Game.scene.add(ceil);
      if (dx > dz) {
        const wallN = new THREE.Mesh(new THREE.PlaneGeometry(dx + 1, 3), matWall);
        wallN.position.set(cx, 1.5, cz - w/2); wallN.receiveShadow=true; wallN.castShadow=true; Game.scene.add(wallN);
        const wallS = new THREE.Mesh(new THREE.PlaneGeometry(dx + 1, 3), matWall);
        wallS.position.set(cx, 1.5, cz + w/2); wallS.rotation.y = Math.PI; wallS.receiveShadow=true; wallS.castShadow=true; Game.scene.add(wallS);
        const bbN = new THREE.Mesh(new THREE.BoxGeometry(dx + 1, 0.12, 0.04), matTrim);
        bbN.position.set(cx, 0.06, cz - w/2); Game.scene.add(bbN);
        const bbS = new THREE.Mesh(new THREE.BoxGeometry(dx + 1, 0.12, 0.04), matTrim);
        bbS.position.set(cx, 0.06, cz + w/2); Game.scene.add(bbS);
        if (Math.random() < 0.5) {
          const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, dx, 10), matTrim);
          pipe.rotation.z = Math.PI / 2; pipe.position.set(cx, 2.75, cz); pipe.castShadow = true; Game.scene.add(pipe);
        }
      } else {
        const wallE = new THREE.Mesh(new THREE.PlaneGeometry(dz + 1, 3), matWall);
        wallE.position.set(cx + w/2, 1.5, cz); wallE.rotation.y = -Math.PI/2; wallE.receiveShadow=true; wallE.castShadow=true; Game.scene.add(wallE);
        const wallW = new THREE.Mesh(new THREE.PlaneGeometry(dz + 1, 3), matWall);
        wallW.position.set(cx - w/2, 1.5, cz); wallW.rotation.y = Math.PI/2; wallW.receiveShadow=true; wallW.castShadow=true; Game.scene.add(wallW);
        const bbE = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.12, dz + 1), matTrim);
        bbE.position.set(cx + w/2, 0.06, cz); Game.scene.add(bbE);
        const bbW = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.12, dz + 1), matTrim);
        bbW.position.set(cx - w/2, 0.06, cz); Game.scene.add(bbW);
        if (Math.random() < 0.5) {
          const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, dz, 10), matTrim);
          pipe.position.set(cx, 2.75, cz); pipe.castShadow = true; Game.scene.add(pipe);
        }
      }
    }
  },
'''

# ---------------------------------------------------------------------------
# bug 修复：致命未定义变量 + B 插入损坏
# ---------------------------------------------------------------------------
FIXES = [
    # 致命崩溃（活跃渲染路径）
    ('floorBGeo', 'floorGeo'),
    ('floorBBGeo', 'floorGeo'),
    ('ringBGeo', 'ringGeo'),
    ('ringBMat', 'ringMat'),
    ('ringBBGeo', 'ringGeo'),
    ('ringBBMat', 'ringMat'),
    ('floorBBBMat', 'floorMat'),
    ('ceilBBBMat', 'ceilMat'),
    ('floorTexBture', 'floorTexture'),
    ('movBBeTo', 'moveTo'),
    # position 损坏
    ('posBBition', 'position'),
    ('posBBBition', 'position'),
    ('posBBBBition', 'position'),
    ('posBBBBBition', 'position'),
    ('posBBBBBBition', 'position'),
    ('pBBBosition', 'position'),
    ('pBBBBosition', 'position'),
    # random / distanceTo
    ('rBBBBandom', 'random'),
    ('dBBistanceTo', 'distanceTo'),
    ('dBBBistanceTo', 'distanceTo'),
    ('dBBBBistanceTo', 'distanceTo'),
    ('distBanceTo', 'distanceTo'),
    # particles / cost
    ('pBBarticles', 'particles'),
    ('costBPerLevel', 'costPerLevel'),
    # 武器
    ('wBBeapons', 'weapons'),
    ('wBBBeapons', 'weapons'),
    ('wBBBid', 'wid'),
    ('wBBBBeaponId', 'weaponId'),
    ('wBBBBBeaponId', 'weaponId'),
    ('wBBlist', 'wlist'),
    # 任务
    ('qBuestId', 'questId'),
    ('qBBuestId', 'questId'),
    ('qBBBuestId', 'questId'),
    ('qBBuestProgress', 'questProgress'),
    ('qBBBBuestProgress', 'questProgress'),
    # 制造
    ('rBBBBBecipes', 'recipes'),
    ('canCrBBBBBaft', 'canCraft'),
    # delta / head / edge / 颜色
    ('dBBBelta', 'delta'),
    ('headBBMesh', 'headMesh'),
    ('headBBBMesh', 'headMesh'),
    ('edgeBBGeoH', 'edgeGeoH'),
    ('edgeBGeoV', 'edgeGeoV'),
    ('setRG(', 'setRGB('),
    ('const defBB = this.defBB', 'const def = this.def'),
]

# 结构修复：Monster._createModel 缺少结尾（return group; + }），且 update 方法头缺失，
# 导致 update 方法体被并入 _createModel，使 const def 与 _createModel 内的 def 冲突。
# 同时修复 distB -> dist（switch 里引用的是 dist）、distBanceTo -> distanceTo、defBB -> def。
STRUCT_FIX = (
    "    }\n\n\n\n    const distB = this.position.distBanceTo(playerPos);\n    const defBB = this.defBB;",
    "    }\n    return group;\n  }\n\n  update(delta, playerPos, walls) {\n    const dist = this.position.distanceTo(playerPos);\n    const def = this.def;"
)

# 共享画布修复（贴图互相覆盖）
CANVAS_FIXES = [
    (
        "    if (!this._canvas) { this._canvas = document.createElement('canvas'); }\n"
        "    this._canvas.width = size; this._canvas.height = size;\n"
        "    if (!this._ctx) this._ctx = this._canvas.getContext('2d');",
        "    this._canvas = document.createElement('canvas');\n"
        "    this._canvas.width = size; this._canvas.height = size;\n"
        "    this._ctx = this._canvas.getContext('2d');"
    ),
    (
        "    if (!this._normalCanvas) this._normalCanvas = document.createElement('canvas');\n"
        "    this._normalCanvas.width = size; this._normalCanvas.height = size;\n"
        "    const nctx = this._normalCanvas.getContext('2d');",
        "    const nmc = document.createElement('canvas'); nmc.width = size; nmc.height = size;\n"
        "    const nctx = nmc.getContext('2d');"
    ),
    (
        "    const tex = new THREE.CanvasTexture(this._normalCanvas);",
        "    const tex = new THREE.CanvasTexture(nmc);"
    ),
    (
        "    if (!this._roughCanvas) this._roughCanvas = document.createElement('canvas');\n"
        "    this._roughCanvas.width = size; this._roughCanvas.height = size;\n"
        "    const rctx = this._roughCanvas.getContext('2d');",
        "    const rmc = document.createElement('canvas'); rmc.width = size; rmc.height = size;\n"
        "    const rctx = rmc.getContext('2d');"
    ),
    (
        "    const tex = new THREE.CanvasTexture(this._roughCanvas);",
        "    const tex = new THREE.CanvasTexture(rmc);"
    ),
]

def main():
    s = read()
    orig_size = len(s)
    orig_hash = hashlib.md5(s.encode()).hexdigest()
    log = []

    if MARKER in s:
        print('ALREADY APPLIED — skip')
        return

    # 0) 结构修复：恢复 _createModel 结尾 + update 方法头（必须先于 FIXES）
    sc = s.count(STRUCT_FIX[0])
    if sc != 1:
        print('FATAL: STRUCT_FIX anchor count=%d (expected 1)' % sc); sys.exit(1)
    s = s.replace(STRUCT_FIX[0], STRUCT_FIX[1])
    log.append('STRUCT 恢复 _createModel 结尾 + update 方法头')

    # 1) 致命 bug 修复
    for old, new in FIXES:
        c = s.count(old)
        if c > 0:
            s = s.replace(old, new)
            log.append('FIX  %-28s -> %-16s x%d' % (repr(old), repr(new), c))

    # 2) 共享画布修复
    for old, new in CANVAS_FIXES:
        c = s.count(old)
        if c != 1:
            log.append('WARN canvas-fix count=%d for: %s' % (c, old[:50]))
        s = s.replace(old, new)

    # 3) 插入新贴图（在 TextureFactory 末尾 '};' 前，锚定 const AudioSystem）
    audio_anchor = 'const AudioSystem = {'
    ai = s.find(audio_anchor)
    if ai == -1:
        print('FATAL: AudioSystem anchor not found'); sys.exit(1)
    # 在 TextureFactory 结束 '};' 前插入：找到 paperTexture 结束后的 '  }\n};'
    tail_anchor = '  }\n};\nconst AudioSystem = {'
    ti = s.rfind(tail_anchor, 0, ai + 40)
    if ti == -1:
        print('FATAL: TextureFactory closing anchor not found'); sys.exit(1)
    # 把 paperTexture 结尾 '  }' 改为 '  },' 并追加新贴图
    s = s[:ti] + '  },\n' + NEW_TEXTURES + '\n};\nconst AudioSystem = {' + s[ti + len(tail_anchor):]
    log.append('ADD  wallPanelTexture + concreteTexture')

    # 4) 替换 _buildRoom / _buildCorridor
    room_anchor = '  _buildRoom(room, matWall, matFloor, matCeil, cfg) {'
    corr_anchor = '  _buildCorridor(corr, matWall, matFloor, matCeil, cfg) {'
    item_anchor = '  _buildItem(item) {'
    r0 = s.find(room_anchor)
    c0 = s.find(corr_anchor, r0)
    i0 = s.find(item_anchor, c0)
    if r0 == -1 or c0 == -1 or i0 == -1:
        print('FATAL: build fn anchors not found (%d,%d,%d)' % (r0, c0, i0)); sys.exit(1)
    s = s[:r0] + NEW_BUILD_ROOM + NEW_BUILD_CORRIDOR + s[i0:]
    log.append('UPGRADE _buildRoom + _buildCorridor')

    # 5) 写入 + 标记
    s = MARKER + '\n' + s
    write(s)
    new_hash = hashlib.md5(s.encode()).hexdigest()
    print('size before/after: %d / %d bytes' % (orig_size, len(s)))
    print('orig md5:', orig_hash)
    print('new  md5:', new_hash)
    for l in log:
        print(l)

if __name__ == '__main__':
    main()
