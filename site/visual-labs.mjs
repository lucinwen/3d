export function visualLabs() {
  return `<main id="main" class="visual-labs">
    <header class="lesson-hero lab-hero">
      <nav aria-label="所在位置"><a href="index.html#course-map">课程地图</a></nav>
      <h1>交互图解</h1>
      <p>拖动参数，观察蒙皮变形和生产指标如何改变。</p>
    </header>
    <section id="lab-35" class="lab-card" aria-labelledby="lab-35-heading">
      <div class="section-header"><div><p class="lab-index">第 35 讲</p><h2 id="lab-35-heading">弯肘时，蒙皮有多薄？</h2></div><a href="lesson-35.html">阅读本讲</a></div>
      <div class="lab-layout">
        <div class="lab-plot skinning-plot"><canvas width="940" height="430" role="img" aria-label="线性混合蒙皮与体积保持对肘关节截面的影响"></canvas></div>
        <div class="lab-controls">
          <label for="bend-angle">肘关节弯曲角度 <output id="angle-value" for="bend-angle">90°</output></label>
          <input type="range" id="bend-angle" min="0" max="150" step="1" value="90">
          <div class="range-scale" aria-hidden="true"><span>0°</span><span>150°</span></div>
          <dl class="lab-readouts">
            <div><dt><i class="key key-violet"></i>线性混合（LBS）</dt><dd id="lbs-width">0.354 m</dd></div>
            <div><dt><i class="key key-mint"></i>体积保持示意</dt><dd>0.500 m</dd></div>
          </dl>
          <p>等权时，LBS 截面宽度为 0.5 × cos(角度 / 2) 米。图解对应夹具中的肘环截面，实际资产还需测邻环和穿插。</p>
        </div>
      </div>
    </section>
    <section id="lab-33" class="lab-card" aria-labelledby="lab-33-heading">
      <div class="section-header"><div><p class="lab-index">第 33 讲</p><h2 id="lab-33-heading">同一套产线，哪版交得更准时？</h2></div><a href="lesson-33.html">阅读本讲</a></div>
      <div class="lab-layout">
        <div class="lab-plot metrics-plot" role="group" aria-label="旧版与新版的有证据按时交付比例">
          <div class="metric-row"><span>旧版</span><div class="metric-track" aria-hidden="true"><div id="metric-base" class="metric-bar"></div></div><strong id="metric-base-result">75.0%</strong></div>
          <div class="metric-row"><span>新版</span><div class="metric-track" aria-hidden="true"><div id="metric-new" class="metric-bar newer"></div></div><strong id="metric-new-result">70.8%</strong></div>
          <div class="metric-scale" aria-hidden="true"><span>0%</span><span>50%</span><span>100%</span></div>
        </div>
        <div class="lab-controls">
          <label for="standard-mix">标准件占比 <output id="mix-value" for="standard-mix">50%</output></label>
          <input type="range" id="standard-mix" min="0" max="100" step="1" value="50">
          <div class="range-scale" aria-hidden="true"><span>0% · 全重型件</span><span>100% · 全标准件</span></div>
          <p id="metric-explanation">旧版高 4.2 个百分点。</p>
          <p>两版使用同一流量权重，且仅计入验收证据齐全的任务。标准件占比在约 66.7% 时，排序发生变化。</p>
        </div>
      </div>
    </section>
  </main>`;
}
