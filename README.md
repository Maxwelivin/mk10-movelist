# MK10 招式表（PS4）

Mortal Kombat X 全角色招式表與基本操作表，按鍵已換成 PS4 預設鍵位。

- 網頁：https://maxwelivin.github.io/mk10-movelist/
- 收錄：33 位角色（含 DLC），每位角色各變體（Variation）分開的普通技、招式串、必殺技、X-Ray、Fatality／Stage Fatality／Brutality／Hidden Brutality，另有 8 個場景 Brutality
- 內容：上中下段屬性與幀數（3,039 個招式）、招式串縮排在起手普通技下、角色篩選、招式搜尋、「面向左」方向反轉、「簡約」黑底一行一招版面
- iOS 主畫面 App（PWA，可離線）；角色圖片由使用者自行匯入、只存在自己的裝置（IndexedDB），本 repo 不含任何官方圖片

資料整理自 [MKKomplete](https://icemantraveler.github.io/mkksg/mk10/default_ps.htm) 與 [Altar of Gaming](https://altarofgaming.com/character/scorpion/mortal-kombat-x/moves/)，並以遊戲內招式表截圖校正。非官方整理；Mortal Kombat 為 Warner Bros. 商標。

## 重建

```
python -I -X utf8 _src/parse.py _raw _src/data.json
python -I -X utf8 _src/parse_frames.py _raw/aog _src
python -I -X utf8 _src/build.py _src dist/index.html
python -X utf8 _src/make_icons.py _src/pwa
python -X utf8 _src/check.py dist/index.html _shots
```

_raw/ 放下載的來源頁面（不納入版本控制）。
