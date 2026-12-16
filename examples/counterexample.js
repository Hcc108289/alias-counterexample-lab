(() => {
  'use strict';
  const read = id => document.getElementById(id);
  const data = JSON.parse(read('observations').textContent);
  const selector = read('budget');
  const methods = ['lcm','prefix'];
  if (!data.cap12 || !selector) return;
  const number = (key,n) => { read(key).textContent = n; };
  const selected = () => methods.find(method => read(method + '-pick').checked) || 'lcm';
  const phase = (frequency,rate,folded) => frequency % rate + ' → ' + folded;
  const range = arm => '0–' + arm.unique_prefix_max + ' Hz';
  const unit = count => count === 1 ? '1 组' : count + ' 组';
  function update() {
    const caseInfo = data[selector.value];
    if (!caseInfo) return;
    for (const method of methods) {
      const arm = caseInfo.arms[method];
      number(method + '-range', range(arm));
      number(method + '-rates', arm.rates.join(' + '));
      number(method + '-sum', arm.cost);
      number(method + '-lcm', arm.lcm);
      number(method + '-pairs', arm.collision_pairs);
    }
    const better = caseInfo.gain;
    const sumL = caseInfo.arms.lcm.cost;
    const sumP = caseInfo.arms.prefix.cost;
    let comparison = better === 0 ?
      '前缀相同。这一档没有发现按前缀选的收益。' :
      '按可分前缀选，多区分起始范围中的 ' + better + ' 个起始整数频率。';
    if (better > 0 && sumL === sumP) comparison += ' 两种方案实际都用 ' + sumL + ' 次/秒。';
    if (caseInfo.arms.lcm.collision_pairs === caseInfo.arms.prefix.collision_pairs)
      comparison += ' 在 0–24 Hz 内，碰撞对数没有减少。';
    number('comparison',comparison);
    number('coverage','完整检查 ' + unit(caseInfo.legal_count) + '合法组合。');
    number('work',caseInfo.work + ' 个签名单元；仅为预定义计量，不是运行时间。');
    const arm = caseInfo.arms[selected()];
    const c = arm.first_collision;
    const witness = read('collision');
    witness.hidden = c === null;
    read('no-collision').hidden = c !== null;
    number('selection', selected() === 'lcm' ? '按共同周期的证据' : '按最长可分前缀的证据');
    if (c) {
      number('collision-title',c.lower + ' Hz 和 ' + c.upper + ' Hz，竟在两路上都一样');
      number('frequency-a',c.lower + ' Hz');
      number('frequency-b',c.upper + ' Hz');
      for (const i of [0,1]) {
        const rate = arm.rates[i], k = c.signature[i];
        number('rate-'+i,rate+' 次/秒');
        number('low-'+i,phase(c.lower,rate,k));
        number('high-'+i,phase(c.upper,rate,k));
      }
      number('earliest','这是扫描频率时第一个出现的重复指纹（' + c.signature.join('，') + '）。并不是之后的每个频率都相同。');
    }
    number('probe-command','python -B -m eureka_sampling probe 24 ' + arm.rates.join(' '));
  }
  selector.addEventListener('change',update);
  for (const method of methods) read(method + '-pick').addEventListener('change',update);
  selector.disabled = false;
  for (const method of methods) read(method + '-pick').disabled = false;
  update();
})();
