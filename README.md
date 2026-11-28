# Live Link Motion（Blender アドオン試作）

外部からリアルタイムに送られてくる位置情報で、Blender 内のオブジェクトを動かすアドオンです。
まずは外部機器なしで試せる **デモモード** 付き。対応 Blender は 4.0 以降想定。

## インストール

1. `live_link_motion.zip` を用意する（中身は `live_link_motion.py` 1ファイル）
2. Blender で Edit → Preferences → Add-ons → Install… から zip を選ぶ
3. 「Live Link Motion」にチェックを入れて有効化
4. 3Dビューポートのサイドバー（Nキー）に **Live Link** タブが出ます

## 使い方（デモモード）

1. パネルの **Create Target Empty** を押す（目印の Empty が作られ、Target に入ります）
   - 既存のオブジェクト（Cube など）を Target に選んでも OK
2. Source = **Demo** のまま **Start** を押す → オブジェクトが自動で動き出します
3. **Stop** で停止。Scale / Smoothing / Update Rate は動かしながら調整できます

## 使い方（UDPモード：自分のプログラムや機器から送る）

1. Source = **UDP / JSON**、Port = 8765（既定）にして Start
2. 送り側から以下の JSON を UDP で送ります（30〜60Hz 目安）

```json
{"pos": [x, y, z]}
{"pos": [x, y, z], "rot_deg": [rx, ry, rz]}
```

- `pos` は Blender の座標系（Z-up）そのまま、単位はメートル想定
- `rot_deg` はオイラー角（度、XYZ）。不要なら省略可
- 座標系が違う機器（Y-up、右手/左手の違いなど）は、送り側で変換するか、Scale と合わせて今後の拡張で軸マッピングを追加してください

動作確認用に、円軌道を送り続けるサンプルがあります（Blender の外で実行）:

```bash
python3 sender_demo.py            # 127.0.0.1:8765 へ送信
python3 sender_demo.py 192.168.1.10 8765   # 別マシンの Blender へ
```

## 仕組み

- 受信は専用スレッドで行い、最新パケットだけを保持（古いものは捨てる）
- Blender 本体への反映は `bpy.app.timers` のコールバック（メインスレッド）で実施
  - bpy はスレッドセーフではないため、スレッドから直接オブジェクトを触らないのが要点
- Smoothing は指数平滑（現在位置から目標へ少しずつ寄せる）

## 次に足せるもの

- OSC 対応（スマホのセンサーアプリから直接姿勢を送る）
- 軸マッピング（X/Y/Z の入れ替え・符号反転）をパネルで設定
- 複数オブジェクト対応（IDごとに別オブジェクトへ）
- 記録機能（受信した動きをキーフレームにベイク）
- 関節角度を受けてアーマチュアのボーンを駆動（FK表示）
