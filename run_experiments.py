"""Reproducible comparison and required evaluation studies; outputs CSV files."""
import csv, statistics, time
from scheduler import load_data,make_events,genetic_algorithm,simulated_annealing

def write_svg(path,series,title):
    width,height=1000,380; left,right,top,bottom=50,25,35,62; panel_w=(width-left-right)/2
    vals=[v for _,curve in series for v in curve]; lo=min(vals); hi=max(vals); span=max(hi-lo,1)
    colors=['#145da0','#e05d44']; parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><rect width="100%" height="100%" fill="white"/><text x="{width/2}" y="22" text-anchor="middle" font-family="Arial" font-size="16">{title}</text>']
    for k in range(5):
        y=top+(height-top-bottom)*k/4; value=hi-span*k/4
        for panel in range(2):
            x0=left+panel*panel_w; parts.append(f'<line x1="{x0:.1f}" y1="{y:.1f}" x2="{x0+panel_w-20:.1f}" y2="{y:.1f}" stroke="#ddd"/>')
        parts.append(f'<text x="{left-8}" y="{y+4:.1f}" text-anchor="end" font-family="Arial" font-size="11">{value:.0f}</text>')
    for i,(name,curve) in enumerate(series):
        pts=[]
        for j,v in enumerate(curve):
            x0=left+i*panel_w; x=x0+(panel_w-20)*j/max(len(curve)-1,1); y=top+(height-top-bottom)*(hi-v)/span; pts.append(f'{x:.1f},{y:.1f}')
        parts.append(f'<polyline fill="none" stroke="{colors[i]}" stroke-width="2" points="{" ".join(pts)}"/><text x="{left+i*panel_w+60}" y="{height-25}" fill="{colors[i]}" font-family="Arial" font-size="12">{name}</text>')
        x0=left+i*panel_w
        parts.append(f'<text x="{x0+panel_w/2:.1f}" y="{height-7}" text-anchor="middle" font-family="Arial" font-size="11">{("Generation" if name=="GA" else "Iteration")} (1–{len(curve)})</text>')
    parts.append('</svg>')
    open(path,'w',encoding='utf-8').write(''.join(parts))

def write(path,rows):
    with open(path,'w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def main():
    data=load_data(); events=make_events(data)
    runs=[]; curves={}
    # Ten reproducible seeds for each approach on the base instance.
    for seed in range(10):
        for alg in ('GA','SA'):
            r=genetic_algorithm(events,data,seed=seed,generations=28,population=10) if alg=='GA' else simulated_annealing(events,data,seed=seed,iterations=350)
            runs.append({'algorithm':alg,'seed':seed,'hard':r['hard'],'soft':r['soft'],'cost':r['cost'],'runtime_s':round(r['runtime'],4),'gaps':r['gaps'],'preferences':r['pref'],'late':r['late'],'spread':r['spread']})
            if seed==0:
                curves[alg]=r['curve']
                with open(f'{alg.lower()}_curve.csv','w',newline='',encoding='utf-8') as f:
                    w=csv.writer(f);w.writerow(['iteration','best_cost']);w.writerows(enumerate(r['curve'],1))
    write_svg('convergence.svg',[(k,curves[k]) for k in ('GA','SA')],'Best-so-far objective, seed 0')
    write('seed_results.csv',runs)
    # Scaling study, single fixed seed per point to limit run time.
    scale=[]
    for pct,n in [(50,8),(100,16),(150,24)]:
        for alg in ('GA','SA'):
            ev=make_events(data,n)
            r=genetic_algorithm(ev,data,seed=17,generations=20,population=8) if alg=='GA' else simulated_annealing(ev,data,seed=17,iterations=250)
            scale.append({'scale_pct':pct,'sections':n,'events':len(ev),'algorithm':alg,'hard':r['hard'],'soft':r['soft'],'runtime_s':round(r['runtime'],4)})
    write('scaling_results.csv',scale)
    # One-factor parameter sensitivity: mutation and cooling rate.
    sens=[]
    for rate in (.05,.12,.25):
        r=genetic_algorithm(events,data,seed=31,generations=24,population=10,mutation=rate)
        sens.append({'algorithm':'GA','parameter':'mutation','value':rate,'hard':r['hard'],'soft':r['soft'],'cost':r['cost'],'runtime_s':round(r['runtime'],4)})
    for cool in (.99,.997,.999):
        r=simulated_annealing(events,data,seed=31,iterations=300,cooling=cool)
        sens.append({'algorithm':'SA','parameter':'cooling','value':cool,'hard':r['hard'],'soft':r['soft'],'cost':r['cost'],'runtime_s':round(r['runtime'],4)})
    write('parameter_results.csv',sens)
    print('Experiments complete: seed_results.csv, scaling_results.csv, parameter_results.csv, GA/SA curves')
    for alg in ('GA','SA'):
        subset=[x for x in runs if x['algorithm']==alg]
        for key in ('hard','soft','runtime_s'):
            vals=[x[key] for x in subset]
            print(alg,key,'mean',round(statistics.mean(vals),3),'sd',round(statistics.stdev(vals),3))
if __name__=='__main__':main()
