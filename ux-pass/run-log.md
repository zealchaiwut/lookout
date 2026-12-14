10:08:01 === UX pass start; MAX_PARALLEL=1; ICA workers; branch ux/lookout/pass
10:08:01 worker p0-setup start (attempt 1)
10:09:23 worker p0-setup ICA rc=0 82s in=36 out=3880 cacheRead=515577 cost=0.17497970000000002
10:10:18 === UX pass start; MAX_PARALLEL=1; ICA workers; branch ux/lookout/pass
10:10:18 worker p0-setup start (attempt 1)
10:11:23 server UP on http://127.0.0.1:9150 (pid 77575)
10:11:23 server stopped (pid 77575)
10:12:16 worker p0-setup ICA rc=0 118s in=50 out=9580 cacheRead=868803 cost=0.26501030000000003
10:12:22 committed: ux-pass: phase 0 setup and page inventory (lookout)
10:12:30 server UP on http://127.0.0.1:9150 (pid 78299)
10:12:30 worker p1-overview start (attempt 1)
10:17:11 worker p1-overview ICA rc=0 280s in=42 out=29829 cacheRead=1524532 cost=0.6967472
10:17:11 worker p1-features start (attempt 1)
10:21:00 worker p1-features ICA rc=0 229s in=44 out=25521 cacheRead=1428790 cost=0.6042995
10:21:00 worker p1-screens start (attempt 1)
10:32:46 worker p1-screens ICA rc=0 706s in=4 out=127 cacheRead=0 cost=1.0659886
10:32:46 worker p1-wiki start (attempt 1)
10:39:09 worker p1-wiki ICA rc=0 382s in=72 out=33717 cacheRead=2680508 cost=0.8453548
10:39:09 worker p1-diagrams start (attempt 1)
10:42:37 worker p1-diagrams ICA rc=0 208s in=42 out=22436 cacheRead=1338510 cost=0.5665525
10:42:37 worker p1-map start (attempt 1)
10:44:55 worker p1-map ICA rc=0 137s in=28 out=14925 cacheRead=660503 cost=0.4039213
10:44:55 worker p1-trace start (attempt 1)
10:48:43 worker p1-trace ICA rc=0 227s in=46 out=21231 cacheRead=1545590 cost=0.6126135000000001
10:48:43 worker p1-findings start (attempt 1)
10:52:53 worker p1-findings ICA rc=0 249s in=56 out=26743 cacheRead=1876726 cost=0.6886496000000001
10:52:53 worker p1-resync start (attempt 1)
10:55:40 worker p1-resync ICA rc=0 167s in=24 out=18562 cacheRead=457942 cost=0.35828969999999993
10:55:40 phase 1 results: overview=ok, features=ok, screens=ok, wiki=ok, diagrams=ok, map=ok, trace=ok, findings=ok, resync=ok
10:55:41 committed: ux-pass: phase 1 diagnose reports (lookout)
10:55:41 worker p1-summary start (attempt 1)
10:57:25 worker p1-summary ICA rc=0 103s in=16 out=10359 cacheRead=245153 cost=0.2397223
10:57:25 committed: ux-pass: SUMMARY (lookout)
10:57:25 === CHECKPOINT: phase 1 complete. Waiting for operator approval of SUMMARY.md before phase 2.
10:57:25 server stopped (pid 78299)
13:44:29 === PHASE 2 start; MAX_PARALLEL=3
13:44:40 worker p2-A1 start (attempt 1)
13:49:49 worker p2-A1 ICA rc=0 308s in=66 out=27123 cacheRead=1876468 cost=0.6450637999999999
13:49:56 committed in ux-shared: ux(shared): A1 Resync panel (S7)
13:49:56 shared A1 ok
13:49:56 worker p2-A2 start (attempt 1)
13:52:25 worker p2-A2 ICA rc=0 149s in=42 out=11481 cacheRead=954123 cost=0.3491213000000001
13:52:32 committed in ux-shared: ux(shared): A2 Tokens and base (S4 S5 S6 S8 S9)
13:52:32 shared A2 ok
13:52:32 worker p2-A3 start (attempt 1)
14:02:10 worker p2-A3 ICA rc=0 577s in=106 out=46929 cacheRead=4075359 cost=1.0997529000000004
14:02:17 committed in ux-shared: ux(shared): A3 Shell and layout (S1 S2 S3 S10 S11 S12)
14:02:17 shared A3 ok
14:02:17 worker p2-A4 start (attempt 1)
14:05:05 worker p2-A4 ICA rc=0 167s in=58 out=12844 cacheRead=838198 cost=0.28322830000000004
14:05:13 committed in ux-shared: ux(shared): A4 Diagram sizing on phone (S13)
14:05:13 shared A4 ok
14:05:25 worker p2-B3-features start (attempt 1)
14:05:26 worker p2-B1-findings start (attempt 1)
14:05:26 worker p2-B2-trace start (attempt 1)
14:10:50 worker p2-B2-trace ICA rc=0 323s in=76 out=30050 cacheRead=2407366 cost=0.7270961
14:10:57 committed in ux-trace: ux(trace): B2 page fixes
14:10:57 worker p2-B2-trace-review1 start (attempt 1)
14:12:50 worker p2-B1-findings ICA rc=0 444s in=112 out=30511 cacheRead=3512213 cost=0.8253028000000002
14:12:58 committed in ux-findings: ux(findings): B1 page fixes
14:12:58 worker p2-B1-findings-review1 start (attempt 1)
14:13:15 worker p2-B3-features ICA rc=0 469s in=92 out=36333 cacheRead=3274033 cost=0.8960597999999999
14:13:22 committed in ux-features: ux(features): B3 page fixes
14:13:22 worker p2-B3-features-review1 start (attempt 1)
14:14:08 worker p2-B2-trace-review1 ICA rc=0 190s in=60 out=14420 cacheRead=1238005 cost=0.38776299999999997
14:14:08 review trace round 1: VERDICT: PASS
14:14:08 committed in ux-trace: ux(trace): review round 1
14:14:19 worker p2-B4-screens start (attempt 1)
14:15:14 worker p2-B1-findings-review1 ICA rc=0 136s in=20 out=9658 cacheRead=408935 cost=0.23868350000000002
14:15:14 review findings round 1: VERDICT: PASS
14:15:14 committed in ux-findings: ux(findings): review round 1
14:15:19 worker p2-B3-features-review1 ICA rc=0 117s in=32 out=10440 cacheRead=567357 cost=0.24982469999999998
14:15:19 review features round 1: VERDICT: PASS
14:15:20 committed in ux-features: ux(features): review round 1
14:15:25 worker p2-B5-wiki start (attempt 1)
14:15:30 worker p2-B6-map start (attempt 1)
14:19:10 worker p2-B5-wiki ICA rc=0 225s in=56 out=21542 cacheRead=1393802 cost=0.5010997000000001
14:19:18 committed in ux-wiki: ux(wiki): B5 page fixes
14:19:18 worker p2-B5-wiki-review1 start (attempt 1)
14:20:12 worker p2-B6-map ICA rc=0 281s in=66 out=16984 cacheRead=2096681 cost=0.5549751000000002
14:20:19 committed in ux-map: ux(map): B6 page fixes
14:20:19 worker p2-B6-map-review1 start (attempt 1)
14:20:33 worker p2-B4-screens ICA rc=0 373s in=118 out=32273 cacheRead=3533310 cost=0.8534670000000001
14:20:41 committed in ux-screens: ux(screens): B4 page fixes
14:20:41 worker p2-B4-screens-review1 start (attempt 1)
14:22:13 worker p2-B5-wiki-review1 ICA rc=0 175s in=38 out=11230 cacheRead=686342 cost=0.2805027
14:22:13 review wiki round 1: VERDICT: FAIL
14:22:13 committed in ux-wiki: ux(wiki): review round 1
14:22:13 worker p2-B5-wiki-fix start (attempt 1)
14:22:29 worker p2-B6-map-review1 ICA rc=0 129s in=34 out=8837 cacheRead=586160 cost=0.22772399999999995
14:22:29 review map round 1: VERDICT: PASS
14:22:30 committed in ux-map: ux(map): review round 1
14:22:40 worker p2-B7-overview start (attempt 1)
14:23:30 worker p2-B5-wiki-fix ICA rc=0 76s in=32 out=6500 cacheRead=463071 cost=0.1597036
14:23:37 committed in ux-wiki: ux(wiki): fix round
14:23:37 worker p2-B5-wiki-review2 start (attempt 1)
14:25:36 worker p2-B5-wiki-review2 ICA rc=0 118s in=38 out=10823 cacheRead=645657 cost=0.2564617
14:25:36 review wiki round 2: VERDICT: PASS
14:25:36 committed in ux-wiki: ux(wiki): review round 2
14:25:46 worker p2-B8-diagrams start (attempt 1)
14:28:32 worker p2-B7-overview ICA rc=0 351s in=74 out=30137 cacheRead=2530486 cost=0.7567415999999999
14:28:39 committed in ux-overview: ux(overview): B7 page fixes
14:28:39 worker p2-B7-overview-review1 start (attempt 1)
14:30:14 worker p2-B8-diagrams ICA rc=0 268s in=84 out=23357 cacheRead=2092038 cost=0.5819343
14:30:19 worker p2-B7-overview-review1 ICA rc=0 99s in=32 out=6873 cacheRead=504958 cost=0.19664480000000004
14:30:19 review overview round 1: VERDICT: PASS
14:30:19 committed in ux-overview: ux(overview): review round 1
14:30:23 committed in ux-diagrams: ux(diagrams): B8 page fixes
14:30:23 worker p2-B8-diagrams-review1 start (attempt 1)
14:30:30 worker p2-B9-resync start (attempt 1)
14:32:14 worker p2-B8-diagrams-review1 ICA rc=0 111s in=30 out=11616 cacheRead=581604 cost=0.2721554
14:32:14 review diagrams round 1: VERDICT: PASS
14:32:14 committed in ux-diagrams: ux(diagrams): review round 1
14:32:57 worker p2-B4-screens-review1 ICA rc=0 736s in=4 out=170 cacheRead=73804 cost=0.6265816
14:32:57 review screens round 1: VERDICT: PASS
14:32:57 committed in ux-screens: ux(screens): review round 1
14:33:33 worker p2-B9-resync ICA rc=0 182s in=42 out=14045 cacheRead=932009 cost=0.34173990000000004
14:33:40 committed in ux-resync: ux(resync): B9 page fixes
14:33:40 worker p2-B9-resync-review1 start (attempt 1)
14:36:03 worker p2-B9-resync-review1 ICA rc=0 142s in=36 out=13615 cacheRead=673441 cost=0.3106561
14:36:03 review resync round 1: VERDICT: PASS
14:36:03 committed in ux-resync: ux(resync): review round 1
14:36:03 phase 2b results: findings=PASS, trace=PASS, features=PASS, screens=PASS, wiki=PASS, map=PASS, overview=PASS, diagrams=PASS, resync=PASS
14:37:27 push ux/lookout/shared: ! [remote rejected] ux/lookout/shared -> ux/lookout/shared (pre-receive hook declined)
error: failed to push some refs to 'https://github.com/zealchai
14:37:29 PR ux/lookout/shared: pull request create failed: GraphQL: Head sha can't be blank, Base sha can't be blank, No commits between develop and ux/lookout/shared, Head ref must be a branch (createPullRequest)
14:38:44 push ux/lookout/findings: ! [remote rejected] ux/lookout/findings -> ux/lookout/findings (pre-receive hook declined)
error: failed to push some refs to 'https://github.com/zeal
14:38:45 PR ux/lookout/findings: pull request create failed: GraphQL: Head sha can't be blank, Base sha can't be blank, No commits between ux/lookout/shared and ux/lookout/findings, Head ref must be a branch, Base ref must be a branc
14:39:59 push ux/lookout/trace: ! [remote rejected] ux/lookout/trace -> ux/lookout/trace (pre-receive hook declined)
error: failed to push some refs to 'https://github.com/zealchaiwu
14:40:01 PR ux/lookout/trace: pull request create failed: GraphQL: Head sha can't be blank, Base sha can't be blank, No commits between ux/lookout/shared and ux/lookout/trace, Head ref must be a branch, Base ref must be a branch (
14:41:26 push ux/lookout/features: ! [remote rejected] ux/lookout/features -> ux/lookout/features (pre-receive hook declined)
error: failed to push some refs to 'https://github.com/zeal
14:41:27 PR ux/lookout/features: pull request create failed: GraphQL: Head sha can't be blank, Base sha can't be blank, No commits between ux/lookout/shared and ux/lookout/features, Head ref must be a branch, Base ref must be a branc
16:51:30 === RE-RUN PHASE 2 on develop 6d746be5 (after sprint 35); Phase 1 evidence is pre-sprint-35
