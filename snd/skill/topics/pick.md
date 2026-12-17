# 挑素材

从一堆候选文件里挑，比如网上找来的几个动物叫声

1. `snd rank "a duck quacking" *.mp3`：按对题程度排序，先排除 `no match` 和 `weak`
2. `snd measure 文件 --json`：按要求筛时长、削波（`clipped_samples` 大于 0 的不要）、几声（`onset_count`）
3. 剩下同类的几个，rank 之间的差距通常只有 z 0.5 左右，不代表好听，不能只取第一名
4. 给用户留 2–3 个，说清排除别的理由，最后一轮让人听

自己做的版本也能一起比：先 `snd make` 出一个放进候选，再一起 rank
