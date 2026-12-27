import duckdb, numpy as np, pandas as pd
from scipy import stats
o=pd.read_parquet('data_clean/orders.parquet'); sn=pd.read_parquet('data_clean/store_nights.parquet')
cu=pd.read_csv('data/customers.csv').merge(pd.read_csv('data/experiment_assignment.csv'))
o['band']=pd.cut(o.ist.dt.hour,[-1,3,11,16,23],labels=['00-04 night','04-12','12-17','17-24'])
p=o[o.since_launch].copy(); p['week']=(p.ist-pd.Timestamp('2026-09-28')).dt.days//7+1
def show(t,x): print(f'\n## {t}\n'+x.round(4).to_string())
e=p.groupby(['city','band'],observed=True)[['gmv','net_revenue','rider_cost','cm_before_store']].sum()
e['orders']=p.groupby(['city','band'],observed=True).size(); e['packaging']=7*e.orders
cost=sn.groupby('city').cost.sum(); e['store']=[float(cost[c]) if b=='00-04 night' else 0.0 for c,b in e.index]
e['cm']=e.cm_before_store-e.store
per=lambda t:t[['gmv','net_revenue','rider_cost','packaging','store','cm']].div(t.orders,axis=0)
show('Unit economics per order by city and band',per(e))
show('Unit economics per order by band',per(e.groupby(level=1,observed=True).sum()))
show('Night fee paid by group',p[p.is_night].groupby('experiment_group')[['delivery_fee','discount','gmv']].mean())
# randomisation
n=cu.experiment_group.value_counts(); print('\nSRM p',stats.chisquare(n).pvalue,n.to_dict())
print('city p',stats.chi2_contingency(pd.crosstab(cu.city,cu.experiment_group)).pvalue)
pre=o[~o.since_launch].groupby('customer_id').agg(pre_orders=('gmv','size'),pre_gmv=('gmv','sum'))
u=cu.set_index('customer_id').join(pre)
night=p[p.is_night].groupby('customer_id').agg(night_orders=('gmv','size'),night_gmv=('gmv','sum'),night_cm=('cm_before_store','sum'))
day=p[~p.is_night].groupby('customer_id').agg(day_orders=('gmv','size'),day_cm=('cm_before_store','sum'))
u=u.join(night).join(day).fillna({k:0 for k in ['pre_orders','pre_gmv','night_orders','night_gmv','night_cm','day_orders','day_cm']})
u['tenure']=(pd.Timestamp('2026-09-28')-pd.to_datetime(u.signup_date)).dt.days
u['converted']=(u.night_orders>0).astype(float); u['total_cm']=u.night_cm+u.day_cm
def test(m,d=u):
    a=d[d.experiment_group=='free_delivery'][m]; b=d[d.experiment_group=='control'][m]
    diff=a.mean()-b.mean(); se=np.sqrt(a.var()/len(a)+b.var()/len(b))
    return dict(metric=m,free=a.mean(),control=b.mean(),diff=diff,lo=diff-1.96*se,hi=diff+1.96*se,lift_pct=100*diff/b.mean(),p=2*stats.norm.sf(abs(diff/se)))
show('Balance before launch',pd.DataFrame([test(m) for m in ['pre_orders','pre_gmv','tenure']]))
rows=[test(m) for m in ['converted','night_orders','night_cm','day_orders','total_cm']]
# AOV and margin per night order: ratio metrics, delta method with the user as the unit
for name,num in [('night_aov','night_gmv'),('night_cm_per_order','night_cm')]:
    v={}
    for g,d in u.groupby('experiment_group'):
        r=d[num].sum()/d.night_orders.sum(); res=d[num]-r*d.night_orders
        v[g]=(r,res.var()/len(d)/d.night_orders.mean()**2)
    diff=v['free_delivery'][0]-v['control'][0]; se=np.sqrt(v['free_delivery'][1]+v['control'][1])
    rows.append(dict(metric=name,free=v['free_delivery'][0],control=v['control'][0],diff=diff,lo=diff-1.96*se,hi=diff+1.96*se,lift_pct=100*diff/v['control'][0],p=2*stats.norm.sf(abs(diff/se))))
show('Experiment effects (margin excludes fixed store cost)',pd.DataFrame(rows))
w=[]
for k,d in p[p.is_night].groupby('week'):
    c=d.groupby('customer_id').size(); x=u[['experiment_group']].assign(x=c).fillna({'x':0}); w.append({'week':k,**test('x',x)})
w=pd.DataFrame(w); show('Weekly night-order lift (novelty check)',w[['week','free','control','lift_pct','lo','hi']])
# bonus 1: do night adopters order more in the day? compare the same users before and after
u['adopter']=u.converted==1
show('Day orders per user per week, night adopters vs others',u.groupby('adopter').apply(lambda d:pd.Series({'users':len(d),'pre':d.pre_orders.mean()/8,'post_day':d.day_orders.mean()/8})))
# bonus 2: 4-week forecast, linear trend + weekday effect
dly=p[p.is_night].groupby(p.ist.dt.normalize()).size()
X=lambda idx,t:np.column_stack([t]+[(idx.dayofweek==i).astype(float) for i in range(7)])
t=np.arange(len(dly))
def fit(tr,idx,ti): return X(idx,ti)@np.linalg.lstsq(X(dly.index[:tr],t[:tr]),dly.values[:tr],rcond=None)[0]
h=len(dly)-14; print('\nholdout MAPE %',100*np.mean(abs(fit(h,dly.index[h:],t[h:])/dly.values[h:]-1)))
idx=pd.date_range(dly.index[-1]+pd.Timedelta(days=1),periods=28)
f=pd.DataFrame({'date':idx,'forecast':fit(len(dly),idx,len(dly)+np.arange(28))}); f.to_csv('data_clean/forecast.csv',index=False)
print('weekly actual',dly.resample('W').sum().to_dict()); show('Forecast by week',f.set_index('date').resample('W').sum())
