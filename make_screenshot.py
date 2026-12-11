"""Create a legible report figure from one generated timetable."""
from pathlib import Path
import csv
from PIL import Image,ImageDraw,ImageFont
from scheduler import load_data,make_events,genetic_algorithm,export_csv

ROOT=Path(__file__).resolve().parent
data=load_data(); events=make_events(data)
r=genetic_algorithm(events,data,seed=42,generations=35,population=12)
export_csv(r,ROOT/'sample_timetable.csv')
W,H=1500,990; img=Image.new('RGB',(W,H),'#f3f6fa'); d=ImageDraw.Draw(img)
def font(size,bold=False):
    names=[r'C:\Windows\Fonts\arialbd.ttf',r'C:\Windows\Fonts\Arial.ttf'] if bold else [r'C:\Windows\Fonts\Arial.ttf']
    for p in names:
        try:return ImageFont.truetype(p,size)
        except OSError:pass
    return ImageFont.load_default()
d.rounded_rectangle((35,25,W-35,H-25),radius=24,fill='white',outline='#d8e0ea',width=2)
d.text((70,55),'Intelligent University Timetable Scheduler',font=font(38,True),fill='#19344f')
d.text((72,112),'Generated demonstration output · GA · Seed 42 · Section BSCS-5A',font=font(22),fill='#50657a')
d.rounded_rectangle((70,160,1430,230),radius=12,fill='#e8f3ed')
d.text((95,180),f"Hard violations: {r['hard']}     Soft penalty: {r['soft']}     Runtime: {r['runtime']:.2f} s",font=font(24,True),fill='#236142')
grid_x,grid_y=90,280; label_w=145; cell_w=205; row_h=108
periods=data['periods']; days=data['days']
d.rectangle((grid_x,grid_y,grid_x+label_w+6*cell_w,grid_y+55+5*row_h),fill='white',outline='#c6d1dc',width=2)
d.rectangle((grid_x,grid_y,grid_x+label_w+6*cell_w,grid_y+55),fill='#17365d')
d.text((grid_x+15,grid_y+16),'Day',font=font(19,True),fill='white')
for j,t in enumerate(periods):
    x=grid_x+label_w+j*cell_w; d.text((x+12,grid_y+16),f'Period {j+1} · {t}',font=font(18,True),fill='white')
byday={}
for a in r['schedule']:
    if a['section']=='BSCS-5A': byday[(a['day'],a['period'])]=a
for day in range(5):
    y=grid_y+55+day*row_h; d.rectangle((grid_x,y,grid_x+label_w,y+row_h),fill='#edf2f8',outline='#c6d1dc',width=1)
    d.text((grid_x+17,y+42),days[day],font=font(21,True),fill='#263f58')
    for p in range(6):
        x=grid_x+label_w+p*cell_w; d.rectangle((x,y,x+cell_w,y+row_h),fill='white',outline='#c6d1dc',width=1)
        a=byday.get((day,p))
        if a:
            color='#d9e9fb' if a['kind']=='lecture' else '#d9f0e3'
            d.rounded_rectangle((x+6,y+7,x+cell_w-6,y+row_h-7),radius=8,fill=color)
            d.text((x+14,y+19),a['course']+' · '+('Lab' if a['kind']=='lab' else 'Theory'),font=font(17,True),fill='#17365d')
            d.text((x+14,y+48),f"Room {a['room']} · {a['teacher']}",font=font(15),fill='#34495e')
            d.text((x+14,y+76),f"{a['duration']} consecutive period(s)",font=font(14),fill='#52606d')
d.text((90,900),'Friday period 4 is reserved for prayer. Labs use a three-period consecutive block.',font=font(17),fill='#52606d')
d.text((90,932),'Synthetic dataset · For demonstration only · Verify before institutional use',font=font(16),fill='#7a4b32')
img.save(ROOT/'sample_timetable.png')
curves={}
for name in ('ga','sa'):
    with (ROOT/f'{name}_curve.csv').open(encoding='utf-8',newline='') as f:
        curves[name.upper()]=[float(row['best_cost']) for row in csv.DictReader(f)]
plot=Image.new('RGB',(1200,520),'white'); q=ImageDraw.Draw(plot)
q.text((40,20),'Convergence: best-so-far objective, seed 0',font=font(29,True),fill='#19344f')
yvals=[v for curve in curves.values() for v in curve]; low=min(yvals); high=max(yvals); span=max(high-low,1)
for pi,name in enumerate(('GA','SA')):
    x0=100+pi*550; y0=90; pw=470; ph=320
    q.text((x0,y0-38),name,font=font(22,True),fill='#145da0' if name=='GA' else '#e05d44')
    for k in range(5):
        y=y0+ph*k/4; v=high-span*k/4
        q.line((x0,y,x0+pw,y),fill='#d8e0e8',width=1); q.text((x0-55,y-9),f'{v:.0f}',font=font(13),fill='#536779')
    curve=curves[name]; points=[]
    for j,v in enumerate(curve):
        x=x0+pw*j/max(len(curve)-1,1); y=y0+ph*(high-v)/span; points.append((x,y))
    q.line(points,fill='#145da0' if name=='GA' else '#e05d44',width=4)
    q.text((x0,y0+ph+16),f"{len(curve)} {'generations' if name=='GA' else 'iterations'}",font=font(15),fill='#536779')
plot.save(ROOT/'convergence.png')
print(f"hard={r['hard']} soft={r['soft']} runtime={r['runtime']:.3f}s")
