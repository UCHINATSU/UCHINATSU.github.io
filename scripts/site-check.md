# 研究者サイトの更新確認

通常は GitHub の main にある data/sitehealth.json と、そこに記載の run の Actions の結果だけで確認できます。

1. 最新の site.yml の実行で研究者情報の取得が実行されたか確認する。公募専用の実行では研究者情報は更新されない。
2. run と attempt が一致する実行の「Verify live Japanese and English pages against this build」が成功したときに公開確認済みとする。失敗・未完了なら公開未確認。ビルド結果だけで公開成功と判断しない。
3. researchmap_direct と directory_checked を区別する。後者は大学の公開総覧との照合で、配分額の基準日は amount_source_as_of。授業は総覧だけでは追加しない。stored_only は総覧にない既存情報、directory_only は掲載を保留した情報。削除・上書きや金額の推測はしない。
4. added、updated、exceptions、feeds の state と last_success を確認。cached は前回値、partial は一部取得。詳細が必要な場合に限り data/directorysync.json の details を読む。source_changed は再確認候補。初検出は発表日を意味しない。
5. 日時は日本時間。直近の同期、公開結果、変更件数と要確認点を日本語で短く回答する。公募の監視と通知は別の定期処理で行う。

表示中のビルドの記録は https://uchinatsu.github.io/portal/site-health.json で確認できます。研究者情報を更新する場合は Actions の Sync researchmap & Deploy で手動実行も可能です。手動実行には公募収集も含まれます。
