# dbus-run-session -- python3.12 -I nmd_bt.py <nmd>
import sys,os,time,tempfile
SRC=sys.argv[1]; sys.argv=['nmd','--session']; T=tempfile.mkdtemp(); open(T+'/wpa','w').write('ctrl_interface=/x\nnetwork={\n\tssid="home"\n\tpsk="12345678"\n}\n'); os.environ['NMD_WPA_CONF']=T+'/wpa'
open(T+'/btpand','w').write('#!/bin/sh\necho "$@" > %s/args\nsleep 0.3\n[ -e %s/refuse ] && exit 1\nexit 0\n'%(T,T)); os.chmod(T+'/btpand',0o755); os.environ['NMD_BTPAND']=T+'/btpand'
g={'__name__':'n'}; exec(compile(open(SRC).read(),'nmd','exec'),g)
import dbus,dbus.service,dbus.mainloop.glib
from gi.repository import GLib
dbus.mainloop.glib.DBusGMainLoop(set_as_default=True); g['log']=lambda m,p=0:print('   log:',m)
sysm={'taps':{},'default':('192.168.88.1','re0'),'lan':True,'cmds':[]}
def run(*c,timeout=5):
    sysm['cmds'].append(c)
    if c[:2]==('/sbin/ifconfig','-l'): return ' '.join(['re0','lo0']+list(sysm['taps']))
    if c[:3]==('/sbin/ifconfig','-g','tap'): return '\n'.join(sysm['taps'])
    if c[0]=='/sbin/ifconfig' and len(c)==2:
        if c[1] in sysm['taps']: a=sysm['taps'][c[1]]; return '%s: flags=1008843<UP,BROADCAST,RUNNING> metric 0\n\tether 02:00:00:00:00:99\n%s'%(c[1],'\tinet %s netmask 0xffffff00 broadcast x\n'%a if a else '')
        if c[1]=='re0' and sysm['lan']: return 're0: flags=8843<UP,RUNNING>\n\tether 00:11:22:33:44:55\n\tinet 192.168.88.5 netmask 0xffffff00 broadcast x\n\tstatus: active\n'
        return '%s: flags=8802<BROADCAST>\n\tether 00:11:22:33:44:55\n\tstatus: no carrier\n'%c[1]
    if c[0]=='/usr/bin/netstat': d=sysm['default']; return 'default %s UGS %s\n'%d if d else ''
    if c[:3]==('/sbin/route','-n','delete'): sysm['default']=None
    if c[:3]==('/sbin/route','-n','add'): sysm['default']=(c[-1],next(iter(sysm['taps'])))
    return ''
g['run']=run; bg=[]; g['run_bg']=lambda *c:(bg.append(c),[sysm['taps'].pop(x[1],None) for x in c if x[-1]=='destroy'])
alive={'v':True}; B=g['BluetoothDevice']; B.pid=lambda s:99999999 if s.ifname in sysm['taps'] and alive['v'] else None
dh=[]; C=g['Core']; C.start_dhcp=lambda s,i,force=False:dh.append(i); C.stop_dhcp=lambda s,i:dh.append('-'+i); C.lease_router=lambda s,i:'192.168.44.1' if i.startswith('tap') else '192.168.88.1'; C.nameservers=lambda s:['192.168.44.1']
bus=dbus.SessionBus(); P='/org/bluez/hci0/dev_D0'; NAP=g['UUID_NAP']; OM=g['IF_OM']; DP='org.freedesktop.DBus.Properties'
b2=dbus.bus.BusConnection(os.environ['DBUS_SESSION_BUS_ADDRESS'])
class Bz(dbus.service.Object):
    @dbus.service.method(OM,out_signature='a{oa{sa{sv}}}')
    def GetManagedObjects(s): return {dbus.ObjectPath(P):{'org.bluez.Device1':dbus.Dictionary({'Address':'02:00:00:00:00:AA','Alias':'Phone','Paired':True,'UUIDs':dbus.Array(['0000110a-0000-1000-8000-00805f9b34fb',NAP],signature='s')},signature='sv')}}
    @dbus.service.signal(OM,signature='oas')
    def InterfacesRemoved(s,p,i): pass
bz=Bz(b2,'/'); bn=dbus.service.BusName('org.bluez',b2)
class Pr(dbus.service.Object):
    @dbus.service.signal(DP,signature='sa{sv}as')
    def PropertiesChanged(s,i,c,v): pass
pr=Pr(b2,P)
core=C(bus); nm=dbus.service.BusName(g['NM'],bus); loop=GLib.MainLoop()
def spin(ms=300): GLib.timeout_add(ms,loop.quit); loop.run()
spin(600)
b3=dbus.bus.BusConnection(os.environ['DBUS_SESSION_BUS_ADDRESS'])
def call(path,iface,m,sig,*a):
    r=[]; b3.call_async(g['NM'],path,iface,m,sig,a,lambda *x:r.append(x[0] if len(x)==1 else x),lambda e:r.append(e),timeout=5)
    for _ in range(100):
        if r: break
        spin(30)
    if isinstance(r[0],Exception): raise r[0]
    return r[0]
NMP=g['NM_PATH']; D=core.devices['bt:02:00:00:00:00:aa']; ga=lambda p,i:call(p,DP,'GetAll','s',i)
p=ga(D.path,g['IF_DEV']); assert p['DeviceType']==5 and p['State']==30 and len(p['AvailableConnections'])==1; assert ga(D.path,g['IF_BT'])['BtCapabilities']==2
cp=p['AvailableConnections'][0]; st=call(cp,g['IF_CONN'],'GetSettings',''); assert st['connection']['type']=='bluetooth' and bytes(st['bluetooth']['bdaddr']).hex()=='0200000000aa' and st['bluetooth']['type']=='panu' and not st['connection']['autoconnect']; print('ok: phone shown,',st['connection']['id'])
# what KDE's "Setup NAP network" sends
new=dbus.Dictionary({'connection':dbus.Dictionary({'type':'bluetooth','id':'x'},signature='sv'),'bluetooth':dbus.Dictionary({'bdaddr':dbus.ByteArray(bytes.fromhex('0200000000aa')),'type':'panu'},signature='sv')},signature='sa{sv}')
assert call(NMP+'/Settings',g['IF_SETTINGS'],'AddConnection','a{sa{sv}}',new)==cp
def connect():
    ac=call(NMP,g['NM'],'ActivateConnection','ooo',cp,D.path,'/'); assert D.state==40; sysm['taps'][D.ifname]=None; return ac
ac=connect(); spin(1200); assert D.state==70 and dh[-1]==D.ifname and open(T+'/args').read().split()==['-a','02:00:00:00:00:aa','-d','ubt0','-i','tap40','-S','NAP']
sysm['taps']['tap40']='192.168.44.7'; core.poll_once(); assert D.state==100 and sysm['default'][1]=='re0'; i=ga(D.path,g['IF_DEV']); assert i['IpInterface']=='tap40'; i4=ga(i['Ip4Config'],g['IF_IP4']); print('ok: connected',i4['AddressData'][0]['address'],i4['Gateway'],ga(ac,g['IF_AC'])['Type'],'- default stays on the cable')
sysm['lan']=False; sysm['default']=None; core.poll_once(); assert sysm['default']==('192.168.44.1','tap40') and ga(NMP,g['NM'])['State']==70 and ga(NMP,g['NM'])['PrimaryConnectionType']=='bluetooth'; print('ok: cable gone, Internet through the phone')
call(NMP,g['NM'],'DeactivateConnection','o',ac); assert D.state==30 and not sysm['taps'] and '-tap40' in dh and not D.ac; print('ok: disconnected, interface removed')
alive['v']=True; connect(); spin(1200); sysm['taps'][D.ifname]='192.168.44.7'; core.poll_once(); assert D.state==100; alive['v']=False; core.poll_once(); assert D.state==30 and not D.ac; print('ok: phone went away'); alive['v']=True
open(T+'/refuse','w'); connect(); spin(1200); assert D.state==30 and not D.ac; os.unlink(T+'/refuse'); print('ok: refused at once')
connect(); spin(1200); D.deadline=0; core.poll_once(); assert D.state==30; print('ok: no address given')
connect(); call(NMP,g['NM'],'DeactivateConnection','o',D.ac.path); spin(900); assert D.state==30 and not D.ac; print('ok: cancelled while connecting')
r=call(NMP,g['NM'],'AddAndActivateConnection','a{sa{sv}}oo',new,'/','/'); assert r[0]==cp; core.disconnect_device(D)
pr.PropertiesChanged('org.bluez.Device1',dbus.Dictionary({'Alias':'Мій телефон'},signature='sv'),dbus.Array([],signature='s')); spin(); assert D.title=='Мій телефон'
connect(); spin(900); bz.InterfacesRemoved(P,['org.bluez.Device1']); spin(); assert 'bt:02:00:00:00:00:aa' not in core.devices and not [c for c in core.connections.values() if c.kind=='bt'] and not sysm['taps']; print('ok: unpaired while connected')
del bn; assert core.connections and core.devices.get('re0'); core.poll_once(); print('ALL OK')
