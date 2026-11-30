# Live Link Motion（Blender アドオン）

外部からリアルタイムに送られてくるデータで、Blender 内のオブジェクトやボーンを動かすアドオンです。
産業用ロボット（関節角→アーマチュア）、3Dキャラクター（ボーン駆動）、工作機械（軸オブジェクト）への展開を想定した構成になっています。対応 Blender は 4.0 以降想定。

## フォルダ構成

```
addon/live_link_motion/   アドオン本体（このフォルダを zip 化してインストール）
  __init__.py             登録・bl_info
  settings.py             パネルの設定項目
  panel.py                サイドバーの UI
  operators.py            Start/Stop・タイマー駆動・テスト用リグ生成
  receivers.py            UDP 受信スレッド（bpy に触らない）
  protocol.py             受信 JSON の解析（bpy 非依存）
  signals.py              内蔵デモ信号
  rigs.py                 テストリグのボーン定義（bpy 非依存）
  urdf.py                 URDF の解析と座標変換（bpy 非依存）
  importer.py             URDF からアーマチュア＋形状を構築、IK 追加
  collision.py            干渉チェックの距離計算（カプセル近似、bpy 非依存）
  monitor.py              干渉チェックの Blender 連携（ボーン収集・色付け）
  drivers.py              オブジェクト／ボーンへの反映（メインスレッド）
  state.py                実行時状態
tests/
  test_collision.py       collision.py の単体テスト
  test_monitor_stub.py    monitor.py の統合テスト（bpy スタブ）
tools/
  sender_demo.py          位置・回転の送信テスト
  sender_robot_demo.py    関節角（J1〜JN、デフォルト6軸）の送信テスト
  sender_character_demo.py キャラのボーン（歩行風モーション）の送信テスト
  sender_multi_demo.py    ターゲット別送信（targets）の送信テスト
  sample_robot.urdf       URDF インポート確認用サンプル（回転3軸＋直動1軸）
docs/
  protocol.md             通信プロトコル仕様
```

## インストール

1. `addon/` フォルダ内の `live_link_motion` フォルダを zip 化する（zip の直下が `live_link_motion/` になる形）
2. Blender で Edit → Preferences → Add-ons → Install… から zip を選ぶ
3. 「Live Link Motion」にチェックを入れて有効化
4. 3Dビューポートのサイドバー（Nキー）に **Live Link** タブが出ます

## 試し方

**デモモード（外部機器なし）**
- 「Create Target Empty」→ Source=Demo → Start：オブジェクトが自動で動きます
- 「Create Robot Rig」→ Source=Demo → Start：簡易ロボットリグの関節が波打つように動きます（Joint Axis の既定は Z）。軸数はパネルの **Robot Axes** で変更できます（デフォルト 6、J1〜JN）
- 「Create Character Rig」→ Source=Demo → Start：ヒューマノイド19ボーンのリグが歩行風に腕と脚を振ります

**UDPモード（自分のプログラム・機器から）**
- Source=UDP / JSON（既定ポート 8765）で Start し、送り側から JSON を送ります。形式は [docs/protocol.md](docs/protocol.md) を参照
- 動作確認: `python3 tools/sender_demo.py`（位置）、`python3 tools/sender_robot_demo.py`（関節角）

**URDF インポート**
- パネルの **Import URDF** から .urdf を選ぶと、関節ツリーからアーマチュア（ボーン名＝関節名）を自動構築し、リンクの見た目（box／cylinder／sphere／mesh）も配置して Target に設定します
- 関節軸は各ボーンに自動設定されるので、あとは関節名で `joints_deg` を送るだけです（回転＝度、直動＝メートル）。確認用サンプル: `tools/sample_robot.urdf`
- **Add IK Controller**: Target のアーマチュアの最長チェーン末端に IK コンストレイントと IKTarget（Empty）を追加し、IKTarget を Additional Targets に登録します。IKTarget へ `pos` を送ると末端が追従します

**干渉チェック（v0.8.0）**
- パネルの **Collision Check** を有効にすると、動作中（Start 中）の毎ティック、対象アーマチュアのボーン同士（自己干渉）と障害物との干渉・接近をチェックします。停止中は **Check Now** で現在の姿勢だけを判定できます
- 近似方法: ボーンは head→tail の線分＋ **Link Radius** のカプセル、障害物は外接球。親子ボーン同士は常時接続しているため対象外です
- 表面同士の距離が **Warning Distance** 以下で「接近」、0 以下で「干渉」と判定し、該当ボーンを色付け（干渉=THEME01／接近=THEME02、色味はテーマ依存）してパネルに最接近ペアと距離を表示します
- 障害物にしたいオブジェクト（床・治具・別機械など）は **Obstacles** に登録します（Target 系のオブジェクトは自動で除外）
- **Stop on Collision** を有効にすると、干渉を検出した時点で自動停止します（干渉したボーンの色付けは残ります）

## 対象別のつなぎ方

- **産業用ロボット**: ボーン名を J1〜JN（軸数は任意、デフォルト 6）にして `joints_deg` で関節角（度）を送る
- **3Dキャラクター**: `bones` でボーンごとに軸＋角度、またはオイラー角を指定。テスト用リグは「Create Character Rig」で生成（Hips／Spine／Chest／Neck／Head／Shoulder・UpperArm・ForeArm・Hand／Thigh・Shin・Foot の .L／.R、計19ボーン）
- **工作機械**: 各軸を別オブジェクトにし、`objects` で名前指定して位置を送る
- **複数ターゲット**: パネルの **Additional Targets** に登録したオブジェクト／アーマチュアにも Target と同じ信号（pos／rot_deg／joints_deg／bones）が届く。ロボットとキャラの同時駆動や、同じ関節角での複数台同期などに
- **ターゲット別送信**: 対象ごとに違う値を送りたい場合はプロトコルの `targets`（キー＝オブジェクト名、中身は pos／rot_deg／joints_deg／bones）を使う。パネルへの登録なしでも名前で届き、同報と併用した場合は `targets` 側が優先。動作確認は `python3 tools/sender_multi_demo.py`（RobotRig と CharacterRig に別々の動きを送信）

## 仕組みの要点

- 受信は専用スレッド、最新パケットのみ保持。Blender への反映はタイマー（メインスレッド）でのみ行う（bpy はスレッドセーフではないため）
- Smoothing は指数平滑。Scale・更新レートはパネルで調整可能

## 今後の拡張候補

- 干渉回避（接近時の自動減速・押し戻し）とモーションプランニング（関節空間の経路探索）
- OSC 対応（スマホのセンサーアプリ等）
- 軸マッピング（座標系変換）をパネル設定に
- 受信した動きのキーフレーム記録（ベイク）
- 関節のリミット（可動範囲）チェックと警告表示
