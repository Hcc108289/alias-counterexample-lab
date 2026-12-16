# 三分钟上手：两只钟为什么还会听错？

## 先用浏览器
解压后双击 `lab/index.html`，不用装 Python 或联网。先看预算 12：共同周期较长的 5、7 两只钟会把 1 Hz 和 6 Hz 都读成 (1,1)。选右边验证 4、7 两只钟：可分范围从 0–5 Hz 扩到 0–8 Hz，但 0–24 Hz 的碰撞仍都是 18 对。再切预算 11，两种方案的实际消耗都为每秒 11 次；切预算 5，只有一组合法选法，两种方案没有差别。默认例在不开脚本时也能阅读。

每一格写的是“取余值 → 折叠结果”；如果取余值超过采样率的一半，就用采样率减去该余数。首个重复的上方频率决定前缀上界。两个签名相同表示在指定模型的两个采样钟上，任意整数拍取到的余弦样本都相同，不是实测信号，也没有说更高频率一律不能区分。

## 自己复算或改假设
在解压根目录打开终端，用 Python 3.12/3.13。以下工作输出使用新目录、放在源码之外，命令不覆盖旧文件。

```text
python -B examples/build_lab.py ../EurekaDemo
python -B -m eureka_sampling verify ../EurekaDemo/development
python -B -m eureka_sampling verify ../EurekaDemo/visible-holdout
python -B -m eureka_sampling truth 6 5 7
```

复制 `examples/clock-plan.json` 到工作目录的 `my-clock-plan.json`，例如只改开发档 cap12 的 `U`（源频率扫描上界）或 `rate_budget`（采样率合计上限）。重新锁定原件和运行，原演示不变。

```text
python -B -m eureka_sampling lock ../my-clock-plan.json ../EurekaLock
python -B -m eureka_sampling search ../EurekaLock dev ../EurekaSearch
python -B -m eureka_sampling search ../EurekaLock holdout ../EurekaVisibleHoldout --development ../EurekaSearch
```

如果工作上限在完整评完合法组合之前用完，只能比较已经完成的共同候选，不能宣布全局最优；不补写“没有反例”。`holdout` 需要同计划全量可重复的开发记录，公包测试例对操作者可见，不等于独立盲测。具体范围见 `COMMANDS.md`（正式源码随附）。

## 本地便携安装（可选）
```text
python -B tools/portable.py build . ../Eureka.pyz
python -B tools/portable.py install ../Eureka.pyz <上一步 SHA-256> ../EurekaInstalled
python -B ../EurekaInstalled/Eureka.pyz probe 24 5 7
```

便携安装不改系统路径；更新使用另一个新目录。若只卸载专用安装夹、保留工作证据，可执行 `python -B tools/portable.py uninstall ../EurekaInstalled <SHA-256>`（仅识别匹配的、未混放其他内容的专用目录）。

范围：同相、整数频率均匀余弦、无噪声。不是调硬件工具；不知道初相、频率不为整数或采样不准时这里不保证结果。对照结果和自己的收据不自动上传。
