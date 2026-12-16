<!-- File: README.ja.md -->
<p>
  <img src="assets/logo.svg" alt="Snaxis" height="96" align="middle">
  &nbsp;
  <a href="https://github.com/marc2825/Snaxis/releases/latest"><img src="https://img.shields.io/badge/version-3.0.4-blue" alt="Version 3.0.4" align="middle"></a>
  <a href="https://www.blender.org/"><img src="https://img.shields.io/badge/Blender-4.0%2B-orange?logo=blender&amp;logoColor=white" alt="Blender 4.0+" align="middle"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--or--later-green" alt="License: GPL-3.0-or-later" align="middle"></a>
</p>

<p>
  <a href="https://extensions.blender.org/add-ons/snaxis/"><img src="https://img.shields.io/badge/Blender%20Extensions-Get%20Snaxis-E87D0D?style=for-the-badge&amp;logo=blender&amp;logoColor=white&amp;labelColor=265787" alt="Blender Extensions で Snaxis を入手"></a>
</p>

<p>
  <a href="README.ja.md"><img src="https://img.shields.io/badge/README-%E2%9C%93%20%E6%97%A5%E6%9C%AC%E8%AA%9E-2ea44f?style=for-the-badge&amp;labelColor=1a7f37" alt="日本語のREADME（表示中）"></a>
  <a href="README.md"><img src="https://img.shields.io/badge/README-English-1f6feb?style=for-the-badge&amp;labelColor=0d419d" alt="README in English"></a>
</p>

**Snaxis（旧称 Smart Clipping）は、移動中に周囲の頂点へガイド線を表示し、直感的なスナップや軸ごとの整列ができる Blender アドオンです。** PowerPoint の[スマートガイド](https://support.microsoft.com/en-us/office/guides-for-arranging-things-on-a-slide-33854dfa-e0d1-43ff-8971-667b19512de3)のような操作感で、オブジェクトや頂点の位置を他の形状の頂点に合わせたり、各軸の座標を素早く揃えたりできます。

![編集モードで頂点を移動し、別のオブジェクトの頂点にスナップした後、X 軸に沿って周囲や同一メッシュ内の頂点と X 座標を揃えていく様子（上：透視投影、下：正面図）](assets/teaser.gif)

`tests/` に、Blender 5.3 で保存した[デモシーン](tests/teaser.blend)と手順付きのテストシーン 7 種（[日本語版](tests/Snaxis-Manual-3.0.4.ja.blend)・[英語版](tests/Snaxis-Manual-3.0.4.en.blend)）があります。

## 主な機能

- **頂点へのスナップ**: 移動中の要素が周囲の頂点に近づくと、ガイド線を表示して正確な位置に吸着します。
- **単一軸の座標整列**: X・Y・Z のうち 1 軸だけ、候補となる頂点の中で最も近い座標に揃えられます。
- **軸・平面拘束との併用**: Blender 標準の移動操作と同様に、軸や平面に拘束したままスナップできます。
- **柔軟な対象切り替え**: オブジェクトモードと編集モードの両方に対応し、スナップ先（同じメッシュ / 選択したオブジェクト / 表示中のすべて / コレクション）を選択できます。日本語 UI にも対応しています。

## インストールと使い方

### Blender 4.2 以降（推奨）

Blender 公式の拡張機能サイト [Blender Extensions](https://extensions.blender.org/add-ons/snaxis/) で公開しています。

1. Blender の **Preferences → Get Extensions** を開きます。オンラインアクセスの許可を求められた場合は許可してください。
2. **Snaxis** を検索し、**Install** をクリックします。

### Blender 4.0 / 4.1、または ZIP からインストールする場合

1. [Releases](https://github.com/marc2825/Snaxis/releases/latest) から、お使いの Blender に合う ZIP をダウンロードします（展開は不要です）。
   - Blender 4.2 以降: `snaxis-vX.Y.Z-extension.zip`（エクステンション）
   - Blender 4.0 / 4.1: `snaxis-vX.Y.Z.zip`（従来形式のアドオン）
2. **Preferences → Add-ons → Install from Disk**（4.1 以前は **Install**）から ZIP ファイルを選択し、有効化します。

### 使い方

オブジェクトまたは頂点を選択して `Shift+F` を押し、マウスで移動します。左クリックで確定、右クリックでキャンセルします。

> **[ZIP 版から Blender Extensions 版への切り替え](docs/details.md#エクステンションか従来形式か)** 先に ZIP から入れた版を無効にしてください。切り替え後に、アドオン設定を設定し直し、ショートカットをご確認ください。

> **[2.x からの更新](docs/details.md#2x-からの更新)** 旧版が別に残る場合は、新版を有効にする前に旧版を無効にしてください。ショートカットと既存の `.blend` の Snaxis 設定もご確認ください。

## 移動中のキー操作

| キー | 動作 |
|---|---|
| 左クリック / `Enter` | 確定 |
| 右クリック / `Esc` | キャンセル |
| `Ctrl`（押している間） | スナップ無効（ぴったり合わせる） / 完全吸着（徐々に引き寄せる） |
| `X` `Y` `Z`（`Shift` 併用で平面） | 軸・平面に拘束 |
| `A` | **座標合わせ** の軸を切り替え（オフ → X → Y → Z） |
| `S` | **スナップ先** を切り替え |
| `PageUp` / `PageDown`（または `Alt`＋ホイール） | スナップ距離（点線の輪）を広げる / 狭める |

移動中はステータスバーにも操作キーが表示されます。

## スナップの設定

サイドバー（`N`）の **ツール** → **Snaxis** を開きます。（最後の 2 項目は **「上限と表示」** にあります。）

| 項目 | 初期値 | 動作 |
|---|---|---|
| スナップ先（`S`） | 可視オブジェクト | { 同じメッシュ \| 選択したオブジェクト \| 可視オブジェクト \| コレクション } からスナップ対象を選びます。 |
| 座標合わせ（`A`） | オフ | 選んだ 1 軸 { X \| Y \| Z } の座標だけを、候補の中で最も近い値に揃えます。**（PowerPoint の [Smart Guides](https://support.microsoft.com/en-us/office/guides-for-arranging-things-on-a-slide-33854dfa-e0d1-43ff-8971-667b19512de3) に近いのはこちらです）** |
| スナップ距離 | 30 px | 移動中の点から候補位置までの **2D 画面上の距離** がこの値（点線の円の半径）以内になると、スナップが働きます。 |
| スナップのしかた | ぴったり合わせる | スナップの挙動に関して、即座にスナップするか、近づくほど強く引き寄せるかを選びます。 |
| スナップ点の上限 | 50,000 点 | 移動開始時に候補として集める点の総数を制限します。円の外の点も含みます。 |

表示や設定の詳細は[操作ガイド](docs/details.md)を参照してください。

## 仕様・注意事項

- **ショートカットの割り当て**: 3D ビューポートで `Shift+F` です（Blender が割り当てていないキー）。キーはアドオン設定から変更・無効化できます。2.2.0 までは `Shift+G`（「グループで選択」「類似選択」の代わり）でした。
- **スナップの基準点**: オブジェクトモードではアクティブオブジェクトの原点、編集モードでは選択した頂点の平均位置が基準となります。
- エクステンションと従来形式を切り替えるときは、片方を無効にしてからもう片方を有効にしてください。切り替え先でアドオン設定を設定し直し、ショートカットを確認してください。[切り替え手順](docs/details.md#エクステンションか従来形式か)
- **v1.x から更新する場合**: 右クリックがキャンセル動作に変更され、頂点へ自動で吸着する挙動が標準になりました。v1.x の「徐々に引き寄せる」挙動は **スナップのしかた** から選択できます。なお、v1.1.x 以前からは先に旧版（モジュール名 `src`）を削除してください。

## リンク

- [操作ガイド](docs/details.md)（[English](docs/details.en.md)） / [変更履歴](CHANGELOG.md) / [開発者向け資料](docs/DEVELOPMENT.md)（英語）
- 質問は [Discussions](https://github.com/marc2825/Snaxis/discussions)、不具合報告は [Issues](https://github.com/marc2825/Snaxis/issues) へお寄せください（[サポート](SUPPORT.md)）。脆弱性は [SECURITY.md](SECURITY.md) の手順に従い、非公開でご報告ください。
- 改善の要望やアイデアも大歓迎です（[Discussions](https://github.com/marc2825/Snaxis/discussions) / [Issues](https://github.com/marc2825/Snaxis/issues)）。

## ライセンス

[GPL-3.0-or-later](LICENSE) Copyright (c) 2026 marc2825

※ v2.0.2 までの版（正式頒布前）は MIT License で配布しています。

## 更新情報

- **2026年12月16日:** 公式審査を通過し、[Blender Extensions](https://extensions.blender.org/add-ons/snaxis/) で公開されました！Blender 4.2 以降では **Preferences → Get Extensions** からインストールできます。
- **2026年11月25日:** 名前を Smart Clipping から Snaxis に変更しました（2.1.1）。旧リポジトリへのリンクもそのまま使えます。
- **2026年11月22日:** [MODELING HAPPY](https://modelinghappy.com/archives/71644) にて Smart Clipping として紹介されました！現在、正式頒布に向けた準備を進めています。
