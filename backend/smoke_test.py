from fastapi.testclient import TestClient
from app.main import app
c = TestClient(app)
root = c.get('/'); print('root', root.status_code, 'FarmerConnect' in root.text)
h = c.get('/health'); print('health', h.status_code, h.json())
for email in ['farmer@demo.com','buyer@demo.com','admin@demo.com']:
    r = c.post('/api/v1/auth/login', json={'email':email,'password':'Demo@123'})
    print(email, r.status_code, r.json().get('user',{}).get('role'))
    tok = r.json()['access_token']; hh={'Authorization':f'Bearer {tok}'}
    if 'farmer' in email:
        ls=c.get('/api/v1/listings/mine',headers=hh).json(); print(' listings',len(ls))
        ops=c.get(f"/api/v1/opportunities/listings/{ls[0]['id']}",headers=hh).json(); print(' opps',len(ops['opportunities']))
    if 'buyer' in email:
        print(' reqs',len(c.get('/api/v1/requirements/mine',headers=hh).json()))
        print(' offers',len(c.get('/api/v1/offers/mine',headers=hh).json()))
    if 'admin' in email:
        ov=c.get('/api/v1/admin/overview',headers=hh); print(' admin overview',ov.status_code,ov.json())
        print(' admin users',len(c.get('/api/v1/admin/users',headers=hh).json()))
print('stats', c.get('/api/v1/intelligence/stats').json())
print('prices', len(c.get('/api/v1/intelligence/prices/history?crop_name=Tomato').json()['points']))
print('forecast', len(c.get('/api/v1/intelligence/prices/forecast?crop_name=Tomato').json()['forecast']))
