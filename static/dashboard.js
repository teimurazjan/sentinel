const data = JSON.parse(document.querySelector('#data').textContent);
const styles = getComputedStyle(document.documentElement);
const color = key => styles.getPropertyValue('--' + key).trim();
const days = data.dates.map(day => new Date(day + 'T12:00').toLocaleDateString(
  'en-US', {month:'short',day:'numeric'}));
const tooltip = {backgroundColor:'#222e3e', cornerRadius:7, padding:12,
  boxPadding:4, boxWidth:9, boxHeight:9, bodySpacing:6, usePointStyle:true};
Chart.defaults.font.family = "Inter, sans-serif";
Chart.defaults.font.size = 11;
Chart.defaults.color = '#96a5ba';
Chart.defaults.animation = false;
const base = {responsive:true,maintainAspectRatio:false};
function shade({chart}) {
  if (!chart.chartArea) return 'transparent';
  const {top,bottom} = chart.chartArea;
  const gradient = chart.ctx.createLinearGradient(0, top, 0, bottom);
  gradient.addColorStop(0,'rgba(52,222,190,.28)');
  gradient.addColorStop(1,'rgba(52,222,190,.009)');
  return gradient;
}
const series = [
  {label:'Reported',data:data.received,borderColor:color('mint'),fill:true,backgroundColor:shade},
  {label:'High & critical',data:data.urgent,borderColor:color('purple'),fill:false}
];
const trend = new Chart(document.getElementById('trend'), {
  type:'line',data:{labels:days, datasets:series},
  options:{ ...base, interaction:{mode:'index',intersect:false}, layout:{padding:{top:5,right:6}},
    elements:{line:{cubicInterpolationMode:'monotone',borderWidth:2.5},
      point:{radius:0,hoverRadius:4,hoverBorderWidth:2,hoverBackgroundColor:color('panel')}},
    plugins:{legend:{display:false},tooltip},
    scales:{
      x:{border:{display:false},grid:{display:false},ticks:{maxRotation:0,padding:9,
        maxTicksLimit:innerWidth < 620 ? 5 : 8}},
      y:{beginAtZero:true,suggestedMax:4,border:{display:false,dash:[4,5]},
        grid:{color:'#2b3444',drawTicks:false},ticks:{maxTicksLimit:6,precision:0,padding:10}}
    }
  }
});
const toggles = document.querySelectorAll('[data-series]');
for (const button of toggles) {
  button.onclick = () => {
    const i = Number(button.dataset.series);
    const visible = !trend.isDatasetVisible(i);
    trend.setDatasetVisibility(i,visible);
    if (!visible) trend.setDatasetVisibility(1-i,true);
    for (const control of toggles) {
      control.setAttribute('aria-pressed',trend.isDatasetVisible(Number(control.dataset.series)));
    }
    trend.update();
  };
}
const links = Array.from(document.querySelectorAll('.cat'));
const ring = new Chart(document.getElementById('ring'), {
  type:'doughnut',
  data:{labels:links.map(a=>a.querySelector('span').textContent), datasets:[{
    data:data.categories,backgroundColor:['mint','purple','blue','gold'].map(color),
    borderWidth:0,spacing:3,borderRadius:3,hoverOffset:5
  }]},
  options:{...base,layout:{padding:4},cutout:'78%',plugins:{legend:{display:false},tooltip:{enabled:false}},
    onHover:(e,items)=>{
      links.forEach((link,i)=>link.classList.toggle('active',items[0]?.index===i));
      e.native.target.style.cursor=items.length?'pointer':'default';
    },
    onClick:(e,items)=>{if(items.length) links[items[0].index].click();}
  }
});
links.forEach((link,i)=>{
  link.onmouseenter = () => {ring.setActiveElements([{datasetIndex:0,index:i}]);ring.update();};
  link.onmouseleave = () => {ring.setActiveElements([]);ring.update();};
});
ring.canvas.onmouseleave=()=>links.forEach(link=>link.classList.remove('active'));
document.fonts.ready.then(()=>{trend.update();ring.update();});
