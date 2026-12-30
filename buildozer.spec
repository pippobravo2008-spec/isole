[app]
title = Isole dei Sigilli
package.name = isoledeisigilli
package.domain = org.giochi
source.dir = .
source.include_exts = py,png
version = 1.0
requirements = python3==3.10.12,hostpython3==3.10.12,pygame
orientation = landscape
fullscreen = 1
icon.filename = %(source.dir)s/icon.png
presplash.filename = %(source.dir)s/presplash.png
android.presplash_color = #144673
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
p4a.branch = v2024.01.21
android.ndk = 25b

[buildozer]
log_level = 2
