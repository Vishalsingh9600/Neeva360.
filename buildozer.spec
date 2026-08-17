[app]
title = Neeva360
package.name = neeva360
package.domain = org.neeva360
source.dir = .
source.include_exts = py,kv,png,jpg,atlas,db
version = 1.0

requirements = python3,kivy==2.3.0,plyer,requests,anthropic,sqlite3

# Location + internet + storage for GPS, sync, and local backups.
android.permissions = INTERNET,ACCESS_FINE_LOCATION,ACCESS_COARSE_LOCATION,ACCESS_NETWORK_STATE,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE

orientation = portrait
fullscreen = 0

android.api = 34
android.minapi = 23
android.archs = arm64-v8a, armeabi-v7a

[buildozer]
log_level = 2
warn_on_root = 1
