# dbus-run-session -- python3.12 -I nmd_wifi.py <nmd>: a model of wpa_supplicant + if_iwx on a fast clock
import sys,os,re,tempfile
SRC=sys.argv[1]; sys.argv=['nmd','--session']; T=tempfile.mkdtemp(); W=T+'/wpa'
open(W,'w').write('ctrl_interface=/x\n'+''.join('network={\n\tssid="%s"\n\tpsk="12345678"\n}\n'%n for n in('home5','home2','cafe'))); os.environ['NMD_WPA_CONF']=W
g={'__name__':'n'}; exec(compile(open(SRC).read(),'nmd','exec'),g)
import dbus,dbus.service,dbus.mainloop.glib,time as rt
from gi.repository import GLib
dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
# virtual clock: every timer of nmd runs on it
class Clock:
    t=1000.0; q=[]; n=0
    def add(c,ms,fn,*a): c.n+=1; c.q.append((c.t+ms/1000,c.n,ms,fn,a)); return c.n
    def go(c,sec):
        end=c.t+sec
        while True:
            d=sorted(x for x in c.q if x[0]<=end)
            if not d: break
            x=d[0]; c.q.remove(x); c.t=x[0]
            if x[3](*x[4]): c.q.append((c.t+x[2]/1000,x[1],x[2],x[3],x[4]))
        c.t=end
ck=Clock()
class GL:
    timeout_add=staticmethod(lambda ms,f,*a:ck.add(ms,f,*a)); timeout_add_seconds=staticmethod(lambda s,f,*a:ck.add(s*1000,f,*a)); idle_add=staticmethod(lambda f,*a:ck.add(0,f,*a))
    def __getattr__(s,n): return getattr(GLib,n)
g['GLib']=GL()
class TM:
    monotonic=staticmethod(lambda:ck.t); time=staticmethod(lambda:1.8e9+ck.t); strftime=rt.strftime
g['time']=TM(); L=[]
def log(m,p=0): L.append((ck.t,m)); print('   %6.1f %s'%(ck.t-1000,m))
g['log']=log
class Wpa:
    """home5: one AP; home2: two.  Association takes 1 s; leaving a live link without DISCONNECT breaks it, as on the real driver"""
    def __init__(s): s.aps={'02:05':['home5',5500,-60],'02:02':['home2',2427,-55],'02:22':['home2',2412,-70]}; s.net={'0':['home5',True,0],'1':['home2',True,0],'2':['cafe',True,0]}; s.up=True; s.state='SCANNING'; s.bss=None; s.user_off=False; s.wedged=False; s.stale=False; s.down_at=-9; s.jumps=[]; s.cmds=[]; s.at=None; s.lastgood=[]
    def link(s,st,b=None): 
        if s.state=='COMPLETED' and st!='COMPLETED': s.down_at=ck.t
        s.state,s.bss=st,b
        d=core.devices['wlan0']; d.handle_event('CTRL-EVENT-CONNECTED' if st=='COMPLETED' else 'CTRL-EVENT-DISCONNECTED') if st in('COMPLETED','DISCONNECTED') else None
    def pick(s):
        c=[(s.net[n][2],a[2],b) for b,a in s.aps.items() for n in s.net if s.net[n][0]==a[0] and s.net[n][1]]
        return max(c)[2] if c else None
    def step(s):
        if not s.up or s.user_off: return True
        if s.state=='SCANNING':
            b=s.pick()
            if b: s.state,s.at='ASSOCIATING',(ck.t,b)
        elif s.state=='ASSOCIATING':
            t,b=s.at
            if b not in s.aps: s.state='SCANNING'
            elif s.stale and ck.t-t>.5: s.stale=False; s.spoiled=t
            elif s.wedged or t-s.down_at<.9 or getattr(s,'spoiled',None)==t:
                if ck.t-t>10: s.link('DISCONNECTED'); s.state='SCANNING'
            elif ck.t-t>1: s.jumps.append(s.aps[b][0]); s.link('COMPLETED',b)
        elif s.state=='COMPLETED' and s.bss not in s.aps: s.link('DISCONNECTED'); s.state='SCANNING'
        return True
    def scan_done(s,only):
        if not only and s.state=='COMPLETED' and s.pick()!=s.bss: s.link('DISCONNECTED'); s.state='SCANNING'; s.jumps.append('BROKEN JUMP')
        core.devices['wlan0'].handle_event('CTRL-EVENT-SCAN-RESULTS'); return False
    def __call__(s,c):
        s.cmds.append(c); w=c.split()
        if c=='STATUS': return 'wpa_state=%s\n'%(s.state if s.up else 'INTERFACE_DISABLED')+('bssid=%s\nssid=%s\n'%(s.bss,s.aps[s.bss][0]) if s.state=='COMPLETED' and s.bss in s.aps else '')
        if c=='LIST_NETWORKS': return 'h\n'+''.join('%s\t%s\tany\t%s\n'%(n,v[0],'' if v[1] else '[DISABLED]') for n,v in s.net.items())
        if c=='SCAN_RESULTS': return 'h\n'+''.join('%s\t%d\t%d\t[WPA2-PSK-CCMP][ESS]\t%s\n'%(b,a[1],a[2]-27,a[0]) for b,a in s.aps.items())
        if w[0]=='BSS' and len(w)==2: return 'bssid=%s\nnoise=-127\nlevel=-85\n'%w[1]
        if w[0]=='SCAN': ck.add(3000,s.scan_done,'TYPE=ONLY' in c)
        if w[0]=='DISABLE_NETWORK': s.net[w[1]][1]=False
        if w[0]=='ENABLE_NETWORK': s.net[w[1]][1]=True
        if w[0]=='SET_NETWORK' and w[2]=='priority': s.net[w[1]][2]=int(w[3])
        if w[0]=='SELECT_NETWORK':
            for n in s.net: s.net[n][1]=n==w[1]
            s.user_off=False
            if not(s.state=='COMPLETED' and s.aps[s.bss][0]==s.net[w[1]][0]):
                if s.state=='COMPLETED': s.link('DISCONNECTED')
                s.state='SCANNING'
        if w[0] in('REASSOCIATE','RECONNECT'):
            s.user_off=False
            if s.state!='COMPLETED': s.state='SCANNING'
        if w[0]=='DISCONNECT': s.user_off=True; s.link('DISCONNECTED')
        return 'OK'
WD=g['WifiDevice']; WD.wpa_open=lambda s:True; WD.kick_dhcp=lambda s:False
def run(*c,timeout=5):
    if c[1:]==('-l',): return 'wlan0 lo0'
    if c[0]=='/sbin/ifconfig' and c[-2:]==('list','sta'): b=wp.bss; return 'ADDR\n' if b not in wp.aps else '%s    5  100 243M %.1f    0      0  43184 EP\n'%(b+':00:00:00:00',100+wp.aps[b][2])
    if c[0]=='/sbin/ifconfig' and len(c)==2: return 'wlan0: flags=8843<%s> metric 0\n\tether 00:11:22:33:44:55\n%s'%('UP,RUNNING' if wp.up else 'BROADCAST','\tinet 192.168.88.71 netmask 0xffffff00 broadcast x\n' if wp.state=='COMPLETED' else '')
    if c[0]=='/usr/bin/netstat' and wp.state=='COMPLETED': return 'default 192.168.88.1 UGS wlan0\n'
    return ''
g['run']=run; bounces=[]
def run_bg(*c):
    if any('down' in x for x in c): bounces.append(ck.t); wp.up=False; wp.link('DISCONNECTED'); ck.add(1000,lambda:(setattr(wp,'up',True),setattr(wp,'wedged',False),False)[-1])
g['run_bg']=run_bg
class SP:
    def __getattr__(s,n): return getattr(__import__('subprocess'),n)
    @staticmethod
    def Popen(*a,**k): return type('P',(),{'poll':lambda s:0})()
g['subprocess']=SP()
bus=dbus.SessionBus(); wp=None; C=g['Core']; core=None; wp=Wpa(); WD.wpa=lambda s,c:wp(c); core=C(bus); D=core.devices['wlan0']; D.driver='iwx'
ck.add(200,wp.step); ck.add(3000,core.tick); ck.add(30000,core.scan_tick)
def con(n): return core.wifi_conn(n.encode())
def cur(): return wp.aps[wp.bss][0] if wp.state=='COMPLETED' and wp.bss in wp.aps else None
ck.go(20); first=cur(); assert first and D.state==100
core.activate(con('home5').path,D.path,'/'); ck.go(12); assert cur()=='home5' and D.state==100 and 'priority=10' in open(W).read(); assert [n for n,s,o in D.networks() if not o]==['0']; print('ok: chosen network, the only one allowed, remembered')
a=D.aps['02:05']; assert a.level==-60 and a.strength()==80,(a.level,a.strength()); print('ok: signal -60 dBm = 80%% (the driver says %d)'%-87)
wp.jumps.clear(); wp.cmds.clear()
for i in range(120):                                      # an hour of use, with the applet asking for scans
    D.RequestScan({}) if i%2 else None; ck.go(30)
sc=[c for c in wp.cmds if c.startswith('SCAN') and c!='SCAN_RESULTS']; assert not wp.jumps and cur()=='home5' and sc and set(sc)=={'SCAN TYPE=ONLY'},(wp.jumps,set(sc)); print('ok: an hour, %d scans, not one jump'%len(sc))
wp.link('DISCONNECTED'); wp.state='SCANNING'; ck.go(1); assert D.ac and D.state==50; ck.go(18); assert cur()=='home5' and D.state==100 and set(wp.jumps)=={'home5'}; print('ok: short loss, same network again')
wp.jumps.clear(); wp.wedged=True; wp.link('DISCONNECTED'); wp.state='SCANNING'; n=len(bounces); ck.go(25); assert cur()=='home5' and len(bounces)==n+1 and set(wp.jumps)=={'home5'}; print('ok: driver stuck, recovered without a reboot')
wp.jumps.clear(); n=len(bounces); wp.stale=True; core.disconnect_device(D); ck.go(3); core.activate(con('home5').path,D.path,'/'); ck.go(7.5); assert cur()=='home5' and len(bounces)==n; print('ok: old session on the access point, second attempt within 7 s, no restart')
wp.stale=True; wp.link('DISCONNECTED'); wp.state='SCANNING'; ck.go(1); wp.down_at=-9; ck.go(12); assert cur()=='home5' and len(bounces)==n,(cur(),bounces); print('ok: the same after a lost link')
ap=wp.aps.pop('02:05'); t=ck.t; ck.go(20); assert cur() is None; ck.go(40); assert cur()=='home2' and D.state==100 and D.ac.conn is con('home2'); print('ok: network gone, the other one after a while'); wp.aps['02:05']=ap
wp.jumps.clear(); ck.go(600); assert cur()=='home2' and not wp.jumps; print('ok: stays there, no going back and forth')
for i in range(6):
    n=('home5','home2')[i%2]; core.activate(con(n).path,D.path,'/'); t=ck.t; ck.go(10); assert cur()==n and D.state==100,(n,cur())
print('ok: six switches by hand, each worked at once')
wp.wedged=True; core.activate(con('home5').path,D.path,'/'); ck.go(30); assert cur()=='home5' and D.state==100; print('ok: switch with a stuck driver')
core.activate(con('home2').path,D.path,'/'); ck.go(10); assert wp.bss=='02:02'; wp.aps['02:02'][2]=-88; ck.go(900); assert wp.bss=='02:22' and D.state==100; j=len(wp.jumps); ck.go(1800); assert len(wp.jumps)==j; print('ok: moved once to the better access point')
core.activate(con('cafe').path,D.path,'/'); ck.go(100); assert cur() in('home5','home2') and D.state==100; print('ok: absent network given up, back on a known one')
core.disconnect_device(D); ck.go(300); assert cur() is None and D.state==30; print('ok: disconnected by hand stays so'); core.activate(con('home5').path,D.path,'/'); ck.go(10); assert cur()=='home5'
core.delete_connection(con('home5')); wp.net.pop('0',None); wp.link('DISCONNECTED'); wp.state='SCANNING'; ck.go(40); assert cur()=='home2'; print('ok: network deleted, the next one taken'); print('ALL OK')
