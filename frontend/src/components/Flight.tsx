import { useEffect, useRef, useState } from 'react';
import { Pause, Play } from 'lucide-react';

const paper = '#faf7f2';

function paint(ctx: CanvasRenderingContext2D, w: number, h: number, t: number, night: boolean) {
  const blue = night ? '#689bff' : '#1b3fcc';
  const navy = night ? '#3155ac' : '#122879';
  const sky = night ? '#101934' : '#e2eafa';
  const ridges = night ? ['#394f87', '#213465', '#0a1129'] : ['#b1c6ed','#779ae2','#3c61c5'];
  function box(color: string, x: number, y: number, width: number, height: number) {
    ctx.fillStyle = color;
    ctx.fillRect(Math.floor(x), Math.floor(y), width, height);
  }
  function disk(color: string, x: number, y: number, r: number) {
    for (let i = -r; i <= r; i++) {
      const d = Math.round(Math.sqrt(r*r-i*i));
      box(color, x-d, y+i, 2*d+1, 1);
    }
  }
  const wrap = (x: number, width: number) => ((x % width) + width) % width;
  box(sky, 0, 0, w, h);
  if (night) {
    // Stable star positions keep the sky still while the terrain scrolls.
    for (let i = 0; i < w / 5; i++) {
      const x = wrap(i * 79.31, w);
      const y = wrap(i * i * 3.57 + 5, h * .66);
      const light = Math.sin(t * 1.6 + i * 2.39);
      const color = light > .5 ? '#fff4cf' : light > -.4 ? '#a6c6ff' : '#6276a8';
      box(color, x, y, 1, 1);
      if (i % 13 === 0 && light > 0) {
        box(color, x - 1, y, 3, 1);
        box(color, x, y - 1, 1, 3);
      }
    }
    const radius = Math.round(h * .18);
    disk('#fff1c0', w * .83, h * .29, radius);
    disk(sky, w * .83 + radius * .46, h * .29 - radius * .36, radius - 2);
  } else {
    disk('#ffac65',w*.83,h*.44,Math.round(h*.23));
    for (let i=0; i<6; i++) box(sky, w*.83-h*.24,h*.47+i*4, Math.ceil(h*.5),1);
  }
  const cloud = night ? '#253760' : paper;
  for (let i=0; i<w/92+2; i++) {
    const x = wrap(i*99-t*(i%2?7:4),Math.ceil(w/92+2)*99)-68;
    const y = Math.round(h*(night ? .55+wrap(i*17,12)/100 : .12+wrap(i*17,43)/100));
    box(cloud,x,y,52,2);
    box(cloud,x+6,y-3,38,3);
    box(cloud,x+13,y-6,23,3);
    box(cloud,x+16,y-8,12,2);
    box(cloud,x+56,y,6,2);
  }
  // Sample the same ridgeline at different depths as the plane flies past.
  for (let layer=0; layer<3; layer++) {
    const color = ridges[layer];
    for (let x=0; x<w; x++) {
      const u=x+Math.floor(t*[3,7,15][layer])+layer*173;
      const peak = Math.abs(wrap(u,112)-56);
      const y=Math.round(h*(.55+layer*.17)+peak*(.61-layer*.19)+6*Math.sin(u*.09)+2*Math.sin(u*.42)+Math.sin(u*2));
      box(color,x,y,1,h);
      if (!layer && peak<18) box(night ? '#8ca4db' : '#f9fbfe',x,y,1,Math.max(0,Math.round(10-peak*.55+2*Math.sin(u))));
      if (layer===2 && u%5===0) {
        const size = Math.round(5+4*Math.sin(u*4));
        for(let k=0;k<size;k++) {
          const d=Math.floor(k/3);
          box(color,x-d,y-size+k,2*d+1,3);
        }
      }
    }
  }
  ctx.save();
  ctx.translate(Math.round(w*(w < 330 ? .51 : .65)+Math.sin(t*.84)*w*.035),Math.round(h*.38+Math.sin(t*1.9)*4));
  for(let i=0;i<5;i++) box('#fff', -42-wrap(t*42+23*i,115),i%2?1:-3,11-i*2,1);
  // Tail, far wing, cockpit, fuselage and near wing in pixel coordinates.
  for(let i=0;i<12;i++) {
    box(blue,-34+Math.floor(i*.34),i-13,5+Math.floor(i*.55),1);
    box('#557de1',-11+i,i-14,9,1);
  }
  box(paper,-32,-10,5,2);
  box(navy,1,-9,14,6);
  box(navy,4,-11,8,2);
  box('#90dafa',3,-8,5,4);
  box('#90dafa',10,-8,4,4);
  box(blue,-31,-3,53,6);
  box(blue,-14,-5,35,9);
  box(navy,-10,4,31,2);
  box(paper,-24,0,45,1);
  box('#ed5929',20,-5,5,10);
  box(navy,25,-2,4,4);
  const blade=Math.round(2+10*Math.abs(Math.sin(t*23)));
  box(night ? '#b7cfff' : navy,28,-blade,1,blade*2);
  box('#ff852e',28,-blade,1,2);
  box('#ff852e',28,blade-2,1,2);
  box(navy,-36,-2,12,2);
  for(let i=0;i<15;i++) {
    box(i>12?navy:blue,-2-i,2+i,13-Math.floor(i*.35),1);
    box('#739df7',-2-i,2+i,2,1);
  }
  box(paper,-14,14,9,1);
  if (night) {
    box('#ff684d', -34, -14, 3, 2);
    box('#fff4bb', 25, -2, 3, 3);
    if (Math.sin(t * 4) > .6) box('#ffffff', -17, 15, 3, 2);
  }
  ctx.restore();
}

export function Flight({ night }: { night: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [moving,setMoving] = useState(() => !window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const elapsed = useRef(0);
  useEffect(() => {
    const el=canvas.current!;
    const ctx=el.getContext('2d')!;
    let frame=0, last=performance.now();
    const draw=()=>paint(ctx,el.width,el.height,elapsed.current,night);
    const resize=new ResizeObserver(()=>{
      el.height=104;
      el.width=Math.round(104*el.clientWidth/Math.max(1,el.clientHeight));
      draw();
    });
    resize.observe(el);
    function tick(now: number) {
      if(now-last>=32) {
        elapsed.current+=Math.min(now-last,100)/1000;
        last=now;
        draw();
      }
      frame=requestAnimationFrame(tick);
    }
    if(moving) frame=requestAnimationFrame(tick);
    return ()=>{resize.disconnect();cancelAnimationFrame(frame)};
  },[moving,night]);
  return <>
    <canvas ref={canvas} aria-hidden="true" className="flight-sky" />
    <button className="flight-control" aria-label={moving?'Pause animation':'Play animation'} onClick={()=>setMoving(!moving)}>
      {moving?<Pause size={15} fill="currentColor"/>:<Play size={15} fill="currentColor"/>}
    </button>
  </>;
}
