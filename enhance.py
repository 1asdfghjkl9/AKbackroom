#!/usr/bin/env python3
"""
画质优化 AKbackroom/index.html（幂等，可重复运行）

改动清单：
1. setPixelRatio 上限（修复高 DPI 设备性能崩溃）
2. 接入 bloom 后处理（EffectComposer + UnrealBloomPass）
3. 渲染循环接入 composer
4. resize 同步 composer
5. 加 HemisphereLight 环境光
6. dirLight 阴影相机补 updateProjectionMatrix()

注意：所有 old 字符串都用足够的上下文锚定，确保 old 不是 new 的子串（幂等安全）。

用法: python3 enhance.py [index.html 路径]
"""
import sys


def enhance(path):
    with open(path, "r", encoding="utf-8") as f:
        html = f.read()

    edits = [
        # 1. setPixelRatio 上限
        (
            "setPixelRatio 上限",
            "        this.renderer.setPixelRatio(window.devicePixelRatio);",
            "        this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));",
        ),
        # 2. bloom 后处理初始化
        (
            "bloom 初始化",
            "        this.renderer.toneMappingExposure = 1.0;\n        document.body.appendChild(this.renderer.domElement);",
            "        this.renderer.toneMappingExposure = 1.0;\n"
            "        // Post-processing: bloom for cinematic glow\n"
            "        this.composer = null;\n"
            "        if (typeof THREE.EffectComposer !== 'undefined' && typeof THREE.UnrealBloomPass !== 'undefined') {\n"
            "          try {\n"
            "            this.composer = new THREE.EffectComposer(this.renderer);\n"
            "            this.composer.addPass(new THREE.RenderPass(this.scene, this.camera));\n"
            "            var bloomPass = new THREE.UnrealBloomPass(\n"
            "              new THREE.Vector2(window.innerWidth, window.innerHeight),\n"
            "              0.5, 0.4, 0.85\n"
            "            );\n"
            "            this.composer.addPass(bloomPass);\n"
            "          } catch (e) {\n"
            "            console.warn('Bloom init failed, fallback to direct render:', e);\n"
            "            this.composer = null;\n"
            "          }\n"
            "        }\n"
            "        document.body.appendChild(this.renderer.domElement);",
        ),
        # 3. 渲染循环接入 composer（锚定 if 条件行 + 渲染调用 + 闭合括号）
        (
            "渲染循环接入 composer",
            "    if (typeof game !== 'undefined' && game.renderer && game.scene && game.camera) {\n"
            "      game.renderer.render(game.scene, game.camera);\n"
            "    }",
            "    if (typeof game !== 'undefined' && game.renderer && game.scene && game.camera) {\n"
            "      if (game.composer) {\n"
            "        game.composer.render();\n"
            "      } else {\n"
            "        game.renderer.render(game.scene, game.camera);\n"
            "      }\n"
            "    }",
        ),
        # 4. resize 同步 composer（锚定 setSize + 闭合括号）
        (
            "resize 同步 composer",
            "          self.renderer.setSize(window.innerWidth, window.innerHeight);\n        });",
            "          self.renderer.setSize(window.innerWidth, window.innerHeight);\n"
            "          if (self.composer) self.composer.setSize(window.innerWidth, window.innerHeight);\n"
            "        });",
        ),
        # 5. HemisphereLight 环境光（锚定 ambient 后的 dirLight 声明）
        (
            "HemisphereLight 环境光",
            "        var ambient = new THREE.AmbientLight(0xffffff, theme.brightness * 0.3);\n"
            "        self.scene.add(ambient);\n"
            "        var dirLight = new THREE.DirectionalLight(0xffffff, theme.brightness);",
            "        var ambient = new THREE.AmbientLight(0xffffff, theme.brightness * 0.3);\n"
            "        self.scene.add(ambient);\n"
            "        var hemiLight = new THREE.HemisphereLight(0xb0c4de, 0x2a1f14, theme.brightness * 0.4);\n"
            "        self.scene.add(hemiLight);\n"
            "        var dirLight = new THREE.DirectionalLight(0xffffff, theme.brightness);",
        ),
        # 6. dirLight 阴影相机投影矩阵更新
        (
            "dirLight 阴影相机投影矩阵",
            "        dirLight.shadow.camera.bottom = -50;\n        self.scene.add(dirLight);",
            "        dirLight.shadow.camera.bottom = -50;\n"
            "        dirLight.shadow.camera.updateProjectionMatrix();\n"
            "        self.scene.add(dirLight);",
        ),
    ]

    changed = 0
    for name, old, new in edits:
        cnt_old = html.count(old)
        cnt_new = html.count(new)
        if cnt_old == 0:
            if cnt_new > 0:
                print(f"  [已应用] {name}")
            else:
                print(f"  [警告] {name}: 未找到匹配（old 和 new 都不存在）")
            continue
        if cnt_old > 1:
            print(f"  [警告] {name}: 匹配 {cnt_old} 处（非唯一），跳过以避免误替换")
            continue
        html = html.replace(old, new, 1)
        changed += 1
        print(f"  [OK] {name}")

    if changed > 0:
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"  共应用 {changed} 处改动，文件大小 {len(html)} 字符")
    else:
        print("  无新改动（文件已是最新）")
    return changed


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python3 enhance.py <index.html 路径>")
        sys.exit(1)
    enhance(sys.argv[1])
