# 指示（2026-12-02）

指示書：`~/Documents/tileQR_research/chats/2026-12-02_model-accuracy-allcpu_brief.md`（pickup）

- 対象：HT 無効・1 ソケットの全機種・全 size。これまでの 57 条件に、不老・弐（各点の最大）4 条件と EPYC 7543 libgomp（届いた size）を別の行で足す。EPYC 7543 libiomp5 は「参考」
- モデル：(1) 今のモデル（τ なし、c, k は理論値）と、c, k を当てはめて 1 機種ずつ抜く交差検証、(2) τ の項を加えた案（beta-tau-model の T3、a は 1 機種ずつ抜く）、(3) 分解モデル（DTSMQR だけ・全機種、4 カーネル・EPYC 7543）
- 物差し：中間発表 p.20 と同じ性能比
- 相談で決めたこと：交差検証は両方を図にする。分解モデルの DTSMQR の ib は nb/8（size は β と同じ平均）。EPYC 7543 の 4 カーネルは gomp の QR 1024 を主、libiomp5 の全 size を参考
- 計測しない
