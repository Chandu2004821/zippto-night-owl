import pandas as pd, streamlit as st
st.set_page_config('Zippto Night Owl', layout='wide')
@st.cache_data
def load():
    o=pd.read_parquet('data_clean/orders.parquet')
    o['week']=o.ist.dt.to_period('W').dt.start_time.dt.date
    o['hour_band']=pd.cut(o.ist.dt.hour,[-1,3,11,16,23],labels=['00-04 night','04-12','12-17','17-24']).astype(str)
    night=o.is_night&o.since_launch
    # Rs 2,300 per store-night, spread over that store-night's orders
    n=o[night].groupby(['store_id',o.ist.dt.date]).order_id.transform('size')
    o['store_cost']=0.0; o.loc[night,'store_cost']=2300/n
    o['cm']=o.cm_before_store-o.store_cost
    return o
o=load(); st.title('Zippto Night Owl: unit economics')
f=o
for col,label in [('city','City'),('hour_band','Hour band'),('week','Week (Monday)'),('experiment_group','Experiment group')]:
    pick=st.sidebar.multiselect(label,sorted(o[col].unique()))
    if pick: f=f[f[col].isin(pick)]
if f.empty: st.warning('No orders match these filters.'); st.stop()
rep=100*(f.groupby('customer_id').size()>=2).mean()
for c,(k,v) in zip(st.columns(6),[('Delivered orders',f'{len(f):,}'),('GMV',f'₹{f.gmv.sum()/1e7:.2f} cr'),('AOV',f'₹{f.gmv.mean():.0f}'),
    ('Margin / order',f'₹{f.cm.mean():.2f}'),('Repeat rate',f'{rep:.1f}%'),('On time',f'{100*f.on_time.mean():.1f}%')]): c.metric(k,v)
st.caption('Repeat rate = customers with 2+ orders within the current filters. Margin includes night store cost since 28 Sep and does not deduct refunds.')
def table(g):
    t=f.groupby(g).agg(orders=('order_id','size'),gmv=('gmv','sum'),aov=('gmv','mean'),margin_per_order=('cm','mean'),on_time_pct=('on_time','mean'))
    t['on_time_pct']*=100
    t['repeat_pct']=f.groupby([g,'customer_id']).size().ge(2).groupby(level=0).mean()*100
    return t.round(2)
metric=st.selectbox('Weekly trend',['margin_per_order','orders','gmv','aov','on_time_pct','repeat_pct'])
st.line_chart(table('week')[metric])
st.subheader('Drill-down')
level=st.radio('Group by',['city','hour_band','experiment_group'],horizontal=True)
st.dataframe(table(level),width='stretch')
city=st.selectbox('Open a city to see its stores',sorted(f.city.unique()))
f=f[f.city==city]; st.dataframe(table('store_id'),width='stretch')
st.subheader('4-week night order forecast (all cities, ignores filters)')
st.line_chart(pd.read_csv('data_clean/forecast.csv',index_col='date'))
st.caption('Linear trend plus weekday effect. 14-day holdout error (MAPE) about 4.6%. Assumes current pricing and store network.')
