# independent pandas rebuild of the headline numbers (no SQL), plus decision scenarios
import pandas as pd, numpy as np, statsmodels.formula.api as smf
o=pd.read_csv('data/orders.csv'); z=o.created_at.str.endswith('Z')
o['ist']=pd.to_datetime(o.created_at.str.rstrip('Z').str.replace('T',' '))+pd.to_timedelta(np.where(z,330,0),unit='m')
o=o.drop_duplicates('order_id'); d=o[~o.is_test&(o.status=='DELIVERED')]
p=d[d.ist>='2026-09-28']; night=p.ist.dt.hour<4
rider=np.where(night,58,p.ist.dt.hour.map(pd.read_csv('data/cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order))
cm=.22*(p.gmv-p.discount)+p.delivery_fee-rider-7
print('orders',len(d),'night share',100*night.mean(),'night cm',(cm[night].sum()-16*56*2300)/night.sum(),'day cm',cm[~night].mean())
q=pd.read_parquet('data_clean/orders.parquet'); q=q[q.since_launch&q.is_night]; s=pd.read_parquet('data_clean/store_nights.parquet')
print('night stores',s.drop_duplicates('store_id').city.value_counts().to_dict())
# scenario: everyone pays Rs 25, free group orders at the control rate
keep=0.6501/((21098*0.7467+20902*0.6501)/42000); base=q[q.experiment_group=='control']
for c,g in q.groupby('city'):
    cost=s[s.city==c].cost.sum(); n=len(g)*keep; m=base[base.city==c].cm_before_store.mean()
    print(c,'cm/order',round(m-cost/n,2),'8-week total',round(n*m-cost),'now',round(g.cm_before_store.sum()-cost))
u=pd.read_csv('data/experiment_assignment.csv').merge(pd.read_csv('data/customers.csv'))
u['tenure']=(pd.Timestamp('2026-09-28')-pd.to_datetime(u.signup_date)).dt.days
u['n']=u.customer_id.map(q.groupby('customer_id').size()).fillna(0)
u['pre']=u.customer_id.map(d[d.ist<'2026-09-28'].groupby('customer_id').size()).fillna(0)
m=smf.ols('n~C(experiment_group)+tenure+pre+C(city)',u).fit(cov_type='HC1'); print('adjusted diff',m.params.iloc[1],m.conf_int().iloc[1].tolist())
