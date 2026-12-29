#!/usr/bin/env python3
"""VelocityOne Flight PC 7001 + Rudder 7012. Lecture seule par défaut.
sudo python3 velocityone.py --virtual  (nécessite python3-evdev et uinput)
Lancer avant le simulateur, arrêter après sa fermeture. Garder les commandes
physiques sans affectation dans le profil de test. Ctrl+C pour arrêter.
"""
import sys, argparse, os, selectors, struct, time
from pathlib import Path
from contextlib import ExitStack

HATS = [(0,-1),(1,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1)]
# Codes Linux ABS_X ... ABS_RZ, ABS_THROTTLE, ABS_RUDDER.
AXES = {'Yoke':[1023]*3, 'Quadrant':[255]*7+[1023], 'Rudder':[65535]*3}
BUTTONS = {'Yoke':20,'Quadrant':14,'Rudder':0}
NEUTRAL = {'Yoke':[512]*3,'Quadrant':[0]*7+[512],'Rudder':[0,0,32767]}
IDS = {'Yoke':0x7101,'Quadrant':0x7102,'Rudder':0x7103}

def decode(name,b):
    if name=='Quadrant':
        if len(b)!=12 or b[0]!=2:
            return
        return ([b[11],*b[3:9],int.from_bytes(b[9:11],'little')&1023],
                int.from_bytes(b[1:3],'little')&0x3fff, [])
    if len(b)!=64 or b[0]!=1:
        return
    if name=='Rudder':
        return list(struct.unpack_from('<3H',b,1)),0,[]
    return ([x&1023 for x in struct.unpack_from('<3H',b,8)],
            int.from_bytes(b[1:4],'little')&0xfffff,
            [HATS[x&15] if x&15<8 else (0,0) for x in b[6:8]])

def discover():
    found={}
    for path in Path('/sys/class/hidraw').glob('hidraw*'):
        d=path/'device'
        try:
            info=(d/'uevent').read_text()
            if 'HID_ID=0003:000010F5:00007001' in info:
                desc=(d/'report_descriptor').read_bytes()
                name={1:'Yoke',2:'Quadrant'}.get(desc[desc.index(b'\x85')+1])
            elif 'HID_ID=0003:000010F5:00007012' in info:
                name='Rudder' if (d/'report_descriptor').read_bytes().startswith(b'\x05\x01') else None
            else:
                continue
            if name:
                found[name]='/dev/'+path.name
        except (FileNotFoundError,ValueError,IndexError):
            continue
    return found

def virtual(name,native=False):
    from evdev import UInput, AbsInfo, ecodes as e
    axes=[(i,AbsInfo(v,0,m,0,0,0)) for i,(v,m) in enumerate(zip(NEUTRAL[name],AXES[name]))]
    if name=='Yoke':
        axes.extend((e.ABS_HAT0X+i,AbsInfo(0,-1,1,0,0,0)) for i in range(4 if native else 2))
    keys=([e.BTN_JOYSTICK+i for i in range(12)]+[e.BTN_TRIGGER_HAPPY1+i for i in range(8)])[:BUTTONS[name]]
    if name=="Yoke" and not native:
        keys.extend(e.BTN_TRIGGER_HAPPY1+i for i in range(8,16))
    # Un bouton inutilisé facilite la classification du palonnier comme joystick.
    ui=UInput({e.EV_ABS:axes,e.EV_KEY:keys or [e.BTN_JOYSTICK]},
              name='V1 Virtual '+name,vendor=0x0000,product=IDS[name],
              bustype=e.BUS_VIRTUAL,phys='v1/'+name)
    return ui,keys

def emit(output,state):
    from evdev import ecodes as e
    ui,keys=output
    axes,mask,hats=state
    if len(keys)==28:
        if hats[1] in HATS:
            mask |= 1 << (20+HATS.index(hats[1]))
        hats=hats[:1]
    for i,x in enumerate(axes):
        ui.write(e.EV_ABS,i,x)
    for i,k in enumerate(keys):
        ui.write(e.EV_KEY,k,(mask>>i)&1)
    for i,x in enumerate(v for pair in hats for v in pair):
        ui.write(e.EV_ABS,e.ABS_HAT0X+i,x)
    ui.syn()

def reserve(name,path):
    from evdev import InputDevice
    base=Path('/sys/class/hidraw')/Path(path).name/'device'
    nodes=list(base.glob('input/input*/event*'))
    if len(nodes)!=1:
        raise SystemExit(f"{name} : interface physique ambiguë ou absente. Relancer ou utiliser --no-grab.")
    dev=InputDevice('/dev/input/'+nodes[0].name)
    try:
        pid=0x7012 if name=='Rudder' else 0x7001
        if (dev.info.bustype,dev.info.vendor,dev.info.product)!=(3,0x10f5,pid):
            raise SystemExit("Identité USB inattendue, arrêt.")
        dev.grab()
    except OSError as err:
        dev.close()
        raise SystemExit(f"{name} : réservation impossible ({err}). Arrête evtest --grab avant de relancer.")
    except BaseException:
        dev.close()
        raise
    print(f"Entrée réservée : {name} {dev.path}",flush=True)
    return dev

def release(grabs,name):
    dev=grabs.pop(name,None)
    if dev is not None:
        dev.close()  # La fermeture libère EVIOCGRAB.

import signal

class Trim:
    def __init__(self):
        self.raw=None
        self.value=512
        self.pending=False
    def request(self,*args):
        self.pending=True
    def center(self):
        self.pending=False
        self.value=512
    def update(self,x):
        if self.raw is not None:
            self.value=max(0,min(1023,self.value+x-self.raw))
        self.raw=x
        return self.value

def run(enable,exclusive=True,native=False):
    with ExitStack() as stack:
        sel=stack.enter_context(selectors.DefaultSelector())
        outputs={}
        if enable:
            import socket
            lock=stack.enter_context(socket.socket(socket.AF_UNIX))
            lock.bind('\0velocityone-v1-virtual')
            for n in AXES:
                outputs[n]=virtual(n,native)
                stack.callback(outputs[n][0].close)
        active,states,grabs={},{},{}
        for name in AXES:
            stack.callback(release,grabs,name)
        trim=Trim()
        signal.signal(signal.SIGUSR1,trim.request)
        print("V2.4 | trim relatif 512/1023",flush=True)
        notify=os.getenv('NOTIFY_SOCKET') if enable else None
        scan=display=0
        quadrant_limit=None
        startup=time.monotonic()+6
        while True:
            if trim.pending:
                trim.center()
                if "Quadrant" in states:
                    states["Quadrant"][0][7]=512
                if enable:
                    from evdev import ecodes
                    ui=outputs["Quadrant"][0]
                    ui.write(ecodes.EV_ABS,ecodes.ABS_RUDDER,512)
                    ui.syn()
                print("Trim recentré à 512",flush=True)
            now=time.monotonic()
            if quadrant_limit is not None and now>=quadrant_limit:
                raise SystemExit("Quadrant muet : arrêt pour éviter les resets USB. Rebrancher le yoke avant de relancer.")
            if notify and now>=startup:
                raise SystemExit("Aucune trame valide : "+", ".join(sorted(set(AXES)-set(states))))
            if now>=scan:
                scan=now+1
                paths=discover()
                for n in ('Yoke','Rudder','Quadrant'):
                    if n not in paths or (n=='Quadrant' and 'Yoke' not in states):
                        continue
                    p=paths[n]
                    if n not in active:
                        try:
                            fd=os.open(p,os.O_RDONLY|os.O_NONBLOCK)
                        except FileNotFoundError:
                            continue
                        stack.callback(close_if_active,active,n,fd)
                        if enable and exclusive:
                            grabs[n]=reserve(n,p)
                        sel.register(fd,selectors.EVENT_READ,n)
                        active[n]=fd
                        if n=='Quadrant':
                            quadrant_limit=time.monotonic()+0.8
                        print('\n',n,p)
            if notify and all(n in states for n in AXES):
                with socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM) as sock:
                    sock.sendto(b'READY=1', '\0'+notify[1:] if notify.startswith('@') else notify)
                notify=None
            for key,_ in sel.select(.1):
                n=key.data
                try:
                    b=os.read(key.fd,256)
                except BlockingIOError:
                    continue
                except OSError:
                    b=b''
                if not b:
                    sel.unregister(key.fd)
                    close_if_active(active,n,key.fd)
                    release(grabs,n)
                    states.pop(n,None)
                    if n=="Quadrant":
                        if quadrant_limit is not None:
                            raise SystemExit("Quadrant déconnecté pendant son initialisation.")
                        trim.raw=None
                        trim.center()
                    if enable:
                        emit(outputs[n],(NEUTRAL[n],0,[(0,0)]*2 if n=='Yoke' else []))
                    continue
                state=decode(n,b)
                if state and n not in states:
                    print("Première trame valide :",n,flush=True)
                    if n=='Yoke':
                        scan=0
                if state and n=="Quadrant":
                    quadrant_limit=None
                    state[0][7]=trim.update(state[0][7])
                if state and states.get(n)!=state:
                    states[n]=state
                    if enable:
                        emit(outputs[n],state)
            if sys.stdout.isatty() and now>=display:
                display=now+.2
                print('\r'+' | '.join(n+' '+str(states.get(n,'en attente')) for n in AXES)+' '*12,end='',flush=True)

def close_if_active(active,n,fd):
    if active.get(n)==fd:
        os.close(active.pop(n))

def test():
    for start in range(1024):
        t=Trim()
        assert t.update(start)==512 and t.update(start)==512
    t=Trim()
    assert [t.update(x) for x in (549,488,264,488,549)]==[512,451,227,451,512]
    t.request()
    assert t.pending
    t.center()
    assert t.update(549)==512 and t.update(550)==513
    t=Trim()
    assert [t.update(x) for x in (0,1023,1022,0,1)]==[512,1023,1022,0,1]
    t=Trim()
    assert [t.update(x) for x in (1023,0,1)]==[512,0,1]
    raw=bytes.fromhex
    assert decode('Rudder',raw('01de5400009b7a').ljust(64,b'\0'))[0]==[21726,0,31387]
    assert decode('Rudder',raw('010000ffffba80').ljust(64,b'\0'))[0]==[0,65535,32954]
    assert decode('Quadrant',raw('020000ffffff000000250215'))[0]==[21,255,255,255,0,0,0,549]
    assert decode('Yoke',raw('0100000000000f060202f8010002').ljust(64,b'\0'))==([514,504,512],0,[(0,0),(-1,0)])
    assert decode('Yoke',b'') is None
    print('Tests de décodage réussis')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--virtual',action='store_true')
    parser.add_argument('--test',action='store_true')
    parser.add_argument("--no-grab",action="store_true",help="Conserver les entrées physiques comme en V1")
    parser.add_argument("--native-pov",action="store_true",help="Deux POV natifs comme en V2.1, sinon POV2 en boutons 21 à 28")
    args=parser.parse_args()
    try:
        test() if args.test else run(args.virtual,not args.no_grab,args.native_pov)
    except KeyboardInterrupt:
        print()
