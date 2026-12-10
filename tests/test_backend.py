import ctypes as c
from pathlib import Path
import threading, time, unittest
lib=c.CDLL(str(Path('tests/backend-test.so').resolve()))
I=c.c_int; H=c.c_void_p
class Params(c.Structure):
 _fields_=[('format',I),('last',I),('bpl',I),('width',I),('lines',I),('depth',I)]
class Device(c.Structure):
 _fields_=[('name',c.c_char_p),('vendor',c.c_char_p),('model',c.c_char_p),('type',c.c_char_p)]
for name,args in {
 'init':[c.POINTER(I),H], 'get_devices':[c.POINTER(c.POINTER(c.POINTER(Device))),I],
 'open':[c.c_char_p,c.POINTER(H)],'close':[H],'cancel':[H],
 'control_option':[H,I,I,H,c.POINTER(I)],'get_parameters':[H,c.POINTER(Params)],
 'start':[H],'read':[H,H,I,c.POINTER(I)],'set_io_mode':[H,I]
}.items():
 fn=getattr(lib,'sane_hp200_'+name);fn.argtypes=args;fn.restype=None if name in ('close','cancel') else I

class BackendTests(unittest.TestCase):
 def setUp(self):
  self.h=H();self.assertEqual(lib.sane_hp200_init(None,None),0)
  self.assertEqual(lib.sane_hp200_open(b'usb',c.byref(self.h)),0)
 def tearDown(self):lib.sane_hp200_close(self.h)
 def setword(self,i,v):
  val=I(v);info=I();rc=lib.sane_hp200_control_option(self.h,i,1,c.byref(val),c.byref(info))
  self.assertEqual(rc,0);return val.value,info.value
 def test_color_stream_crop_and_repeat(self):
  self.setword(3,10*65536);self.setword(4,5*65536)
  self.setword(5,40*65536);self.setword(6,30*65536)
  p=Params();self.assertEqual(lib.sane_hp200_get_parameters(self.h,c.byref(p)),0)
  self.assertEqual((p.width,p.lines,p.depth),(356,295,8))
  for _ in range(2):
   self.assertEqual(lib.sane_hp200_start(self.h),0)
   data=bytearray();buf=c.create_string_buffer(4093);n=I()
   while True:
    rc=lib.sane_hp200_read(self.h,buf,len(buf),c.byref(n))
    if rc==5:break
    self.assertEqual(rc,0);data.extend(buf.raw[:n.value])
   row=bytes(i%251 for i in range(p.bpl))
   self.assertEqual(bytes(data),row*p.lines)
   lib.sane_hp200_cancel(self.h)
 def test_gray_and_resolution_constraint(self):
  value=c.create_string_buffer(b'Gray');info=I()
  self.assertEqual(lib.sane_hp200_control_option(self.h,1,1,value,c.byref(info)),0)
  self.assertEqual(self.setword(2,5000)[0],1200)  # snaps to the highest listed
  self.setword(2,300)
  self.setword(6,2*65536);p=Params()
  lib.sane_hp200_get_parameters(self.h,c.byref(p))
  self.assertEqual((p.format,p.bpl),(0,2486))
  self.assertEqual(lib.sane_hp200_start(self.h),0)
  lib.sane_hp200_cancel(self.h)
  n=I();buf=c.create_string_buffer(32)
  self.assertEqual(lib.sane_hp200_read(self.h,buf,32,c.byref(n)),2)
 def test_cancel_during_start(self):
  result=[];t=threading.Thread(target=lambda:result.append(lib.sane_hp200_start(self.h)))
  t.start();time.sleep(.3);lib.sane_hp200_cancel(self.h);t.join(2)
  self.assertFalse(t.is_alive());self.assertEqual(result,[2])
 def test_invalid_geometry_and_single_open(self):
  self.setword(3,200*65536);self.setword(5,100*65536)
  self.assertEqual(lib.sane_hp200_start(self.h),4)
  h=H();self.assertEqual(lib.sane_hp200_open(b'usb',c.byref(h)),3)
  self.assertEqual(lib.sane_hp200_set_io_mode(self.h,1),1)

 def test_software_resolutions(self):
  self.setword(5,40*65536);self.setword(6,30*65536)  # 474x354 px at 300 dpi
  for dpi,size in {75:(119,89),100:(158,118),150:(237,177),200:(316,236),300:(474,354),600:(948,708),1200:(1896,1416)}.items():
   self.assertEqual(self.setword(2,dpi),(dpi,4))  # exact, RELOAD_PARAMS only
   p=Params();lib.sane_hp200_get_parameters(self.h,c.byref(p))
   self.assertEqual((p.width,p.lines,p.bpl),size+(size[0]*3,))
   val=I();lib.sane_hp200_control_option(self.h,2,0,c.byref(val),None)
   self.assertEqual(val.value,dpi)
   self.assertEqual(lib.sane_hp200_start(self.h),0)
   data=bytearray();buf=c.create_string_buffer(4096);n=I()
   while lib.sane_hp200_read(self.h,buf,len(buf),c.byref(n))==0:data.extend(buf.raw[:n.value])
   self.assertEqual(len(data),p.bpl*p.lines)
  # Unlisted values snap to the nearest listed resolution, never above 1200.
  self.assertEqual(self.setword(2,120),(100,5))
  self.assertEqual(self.setword(2,1000),(1200,5))
  self.assertEqual(self.setword(2,9600),(1200,5))

class BridgeScalingTests(unittest.TestCase):
 def test_downscale_matches_backend_size(self):
  import sys;sys.path.insert(0,str(Path('driver').resolve()))
  import numpy as np, sane_bridge as b
  img=np.full((354,472,3),200,np.uint8);img[:,:236]=10
  for dpi in (75,100,150,200):
   w,h=b.out_size(472,dpi),b.out_size(354,dpi)
   out=b.downscale(img,w,h)
   self.assertEqual((out.shape,out.dtype),((h,w,3),np.uint8))
   self.assertEqual((int(out[0,0,0]),int(out[-1,-1,2])),(10,200))
   self.assertEqual(b.downscale(img[:,:,0],w,h).shape,(h,w))
  self.assertEqual(b.out_size(1,75),1)
  self.assertEqual([b.hardware_dpi(d) for d in (75,150,300,600,1200)],[300,300,300,600,1200])
  self.assertEqual(b.out_size(474,600),948)

class DriverTests(unittest.TestCase):
 """Python driver without a scanner: captured programs and strip decoder."""
 @classmethod
 def setUpClass(cls):
  import sys;sys.path.insert(0,str(Path('driver').resolve()))
  import scanjet200;cls.m=scanjet200
 def test_programs_load(self):
  m=self.m
  for dpi in m.HW_DPIS:
   rows=m.page_rows(dpi)
   ops,blob=m.load_program(rows,dpi=dpi)
   self.assertEqual(ops[-1][0],'CO')  # ends with the scan start write
   _,_,_,off,n=ops[-1][1];self.assertEqual(bytes(blob[off:off+n]),b'\x0f\xff')
  self.assertEqual((m.width(600),m.page_rows(600),m.visible(600)),(5160,7016,4972))
  self.assertEqual((m.width(2400),m.page_rows(2400),m.visible(2400)),(20640,28064,19888))
  for dpi in m.HW_DPIS:self.assertLessEqual(m.X_OFFSET[dpi]+m.visible(dpi),m.width(dpi))
  with self.assertRaises(ValueError):m.load_program(10,dpi=4800)
 def test_calibration_passes_kept(self):
  """1200/2400: only the last (image) pass is patched; calibration passes
  keep their own line counts and every DRAM read waits for data ready."""
  m=self.m
  for dpi in (1200,2400):
   ops,blob=m.load_program(500,dpi=dpi);lincnt=[];regs={}
   for i,(kind,nums) in enumerate(ops):
    if kind=='CO' and nums[:2]==[4,0x83]:
     off,n=nums[-2:]
     for j in range(off,off+n-1,2):regs[blob[j]]=blob[j+1]
     if bytes(blob[off:off+n])==b'\x0f\xff':lincnt.append((regs[0x25]<<16)|(regs[0x26]<<8)|regs[0x27])
    if kind=='CO' and nums[:3]==[4,0x82,0]:k,w=ops[i-1];self.assertEqual((k,w[:2]),('WAIT',[0x100,0x81]));self.assertTrue(w[2]&1)
   self.assertGreater(len(lincnt),5);self.assertEqual(lincnt[-1],1500)
   self.assertTrue(all(v<300 for v in lincnt[:-1]),lincnt)
   self.assertTrue(any(k=='BI' for k,_ in ops) and any(k=='SLEEP' for k,_ in ops))
 def test_replay_wait_and_read(self):
  m=self.m
  sc=m.Scanner.__new__(m.Scanner)
  vals=iter([0x80,0x82,0x01]);sc.reg=lambda a:next(vals)
  self.assertEqual(sc.wait_reg(0x100,0x81,0x01),0x01)
  vals2=iter([0x80]*1000);sc.reg=lambda a:next(vals2)
  with self.assertRaises(RuntimeError):sc.wait_reg(0x100,0x81,0x01,timeout=0)
  sizes=[];sc.bi=lambda n,t:(sizes.append(n),b'x'*min(n,384))[1]
  self.assertEqual(len(sc.read_block(512)),384);self.assertEqual(sizes,[512])
 def test_lines_register_patched(self):
  m=self.m
  for dpi in m.HW_DPIS:
   ops,blob=m.load_program(1234,dpi=dpi);regs={}
   for kind,nums in ops:
    if kind=='CO' and nums[:2]==[4,0x83]:
     off,n=nums[-2:]
     for i in range(off,off+n-1,2):regs[blob[i]]=blob[i+1]
   self.assertEqual((regs[0x25]<<16)|(regs[0x26]<<8)|regs[0x27],1234*3)
   if m.FEED[dpi] is not None:self.assertEqual((regs[0x3d]<<16)|(regs[0x3e]<<8)|regs[0x3f],m.FEED[dpi])
 def test_decode_strips_and_crop(self):
  import numpy as np, tempfile, os
  m=self.m;rows=m.STRIP+40;w=m.width(600)
  rng=np.random.default_rng(0)
  with tempfile.TemporaryDirectory() as tmp:
   raw=os.path.join(tmp,'f.raw');rng.integers(2000,60000,(rows,3,w)).astype('>u2').tofile(raw)
   cal=os.path.join(tmp,'calibration-600.npz')
   np.savez_compressed(cal,white=np.full((w,3),61000,np.float32),dark=np.full((w,3),1500,np.float32),dpi=np.array(600))
   full=m.decode(raw,rows,cal,600)
   self.assertEqual(full.shape,(rows,m.visible(600),3))
   self.assertTrue(np.array_equal(m.decode(raw,rows,cal,600,crop=(7,rows,30,900)),full[7:,30:900]))
   # each sensor line arrives mirrored
   planes=np.fromfile(raw,'>u2').reshape(rows,3,w)
   o=m.X_OFFSET[600];self.assertLessEqual(o+m.visible(600),w)
   ref=np.clip((planes[:,:,::-1].transpose(0,2,1)[:, o:o+m.visible(600)].astype(np.float32)-1500)/59500,0,1)
   self.assertLessEqual(int(np.abs(full.astype(int)-np.rint(np.where(ref<=.0031308,ref*12.92,1.055*ref**(1/2.4)-.055)*255)).max()),1)
   with self.assertRaises(ValueError):m.decode(raw,rows,cal,300)

class BridgeEndToEndTests(unittest.TestCase):
 """sane_bridge.main with a fake scanner: hardware pass, crop and output size."""
 def run_bridge(self,args):
  import sys,io,types,tempfile,os,numpy as np
  sys.path.insert(0,str(Path('driver').resolve()))
  import sane_bridge as b, scanjet200 as m
  calls=[];tmp=tempfile.mkdtemp()
  class Fake:
   def open(self):pass
   def close(self):pass
   def capture(self,rows,path,lamp_off=False,dpi=300):
    calls.append((rows,dpi));np.full((rows,3,m.width(dpi)),30000,'>u2').tofile(str(path))
  def cal(directory,dpi):
   path=Path(tmp)/('calibration-%d.npz'%dpi);w=m.width(dpi)
   np.savez_compressed(str(path),white=np.full((w,3),60000,np.float32),dark=np.zeros((w,3),np.float32),dpi=np.array(dpi))
   return path
  out=io.BytesIO();old=(sys.argv,sys.stdout,b.Scanner,b.calibration_path)
  sys.argv=['sane_bridge.py']+[str(a) for a in args];sys.stdout=types.SimpleNamespace(buffer=out)
  b.Scanner,b.calibration_path=Fake,cal
  try:
   b.main()
  finally:sys.argv,sys.stdout,b.Scanner,b.calibration_path=old
  import struct;magic,w,h,ch=struct.unpack('<4sIII',out.getvalue()[:16])
  self.assertEqual(len(out.getvalue()),16+w*h*ch)
  return calls,(w,h,ch)
 def test_600_is_hardware_pass(self):
  calls,size=self.run_bridge([10,20,100,50,'Color',600])
  self.assertEqual(calls,[(140,600)]);self.assertEqual(size,(200,100,3))
 def test_150_downscales_300_pass(self):
  calls,size=self.run_bridge([10,20,100,50,'Gray',150])
  self.assertEqual(calls,[(70,300)]);self.assertEqual(size,(50,25,1))

class InstallTests(unittest.TestCase):
 """make install into a DESTDIR; menu entry, polkit rule and calibration tools."""
 def test_install_tree(self):
  import subprocess,tempfile,os
  root=Path(__file__).resolve().parents[1]
  with tempfile.TemporaryDirectory() as d:
   subprocess.run(['make','-s','-C',str(root),'install','PREFIX=/usr','DESTDIR='+d,
     'UDEVDIR=/usr/lib/udev/rules.d','SANE_LIBDIR=/usr/lib/sane'],check=True,capture_output=True)
   try:
    t=Path(d)
    for f in ('usr/bin/hp200-calibrate','usr/bin/hp200-calibrate-gui','usr/share/applications/hp200-calibrate.desktop',
              'usr/share/polkit-1/actions/io.github.hp200sane.calibrate.policy','usr/share/hp200-sane/sane_bridge.py',
              'usr/share/hp200-sane/lang.sh','usr/share/hp200-sane/data/hp_1200.txt','usr/lib/sane/libsane-hp200.so.1',
              'etc/sane.d/dll.d/hp200','usr/lib/udev/rules.d/70-hp200-sane.rules'):
     self.assertTrue((t/f).exists(),f)
    self.assertTrue((t/'var/lib/hp200-sane').is_dir())
    for f in t.rglob('*'):
     if f.is_file() and f.suffix not in ('.bin','.1'):
      self.assertNotRegex(f.read_text(errors='replace'),r'@[A-Z]+@',str(f))
    for f in ('usr/bin/hp200-calibrate','usr/bin/hp200-calibrate-gui'):
     subprocess.run(['bash','-n',str(t/f)],check=True)
     self.assertTrue(os.access(str(t/f),os.X_OK))
    self.assertIn('exec.path">/usr/bin/hp200-calibrate<',(t/'usr/share/polkit-1/actions/io.github.hp200sane.calibrate.policy').read_text())
    self.assertIn('Exec=/usr/bin/hp200-calibrate-gui',(t/'usr/share/applications/hp200-calibrate.desktop').read_text())
   finally:
    subprocess.run(['make','-s','-C',str(root),'clean'],check=True)
 def test_find_profile(self):
  import sys,os,tempfile
  sys.path.insert(0,str(Path('driver').resolve()))
  import sane_bridge as b
  with tempfile.TemporaryDirectory() as d:
   (Path(d)/'calibration-600.npz').write_bytes(b'x')
   old=os.environ.get('HP200_CALIBRATION_DIR');os.environ['HP200_CALIBRATION_DIR']=d
   dirs=b.PROFILE_DIRS;b.PROFILE_DIRS=()  # ignore profiles installed on this computer
   try:
    self.assertEqual(b.find_profile(600),Path(d)/'calibration-600.npz')
    with self.assertRaises(RuntimeError):b.find_profile(1200)
   finally:
    b.PROFILE_DIRS=dirs
    if old is None:os.environ.pop('HP200_CALIBRATION_DIR')
    else:os.environ['HP200_CALIBRATION_DIR']=old
 def test_language_files(self):
  """Every key used by the scripts exists, all languages have the keys of en.sh."""
  import re
  root=Path(__file__).resolve().parents[1]
  keys=lambda f:set(re.findall(r'^T\[(\w+)\]=',f.read_text(),re.M))
  en=keys(root/'lang/en.sh')
  for f in (root/'lang').glob('*.sh'):
   self.assertEqual(keys(f),en,f.name)
  used=set()
  for f in ['install.sh','uninstall.sh','calibrate.sh','scripts/hp200-calibrate.in','scripts/hp200-calibrate-gui.in']:
   text=(root/f).read_text()
   used|=set(re.findall(r'\bmsg (\w+)',text))
   for prefix in re.findall(r'\bmsg "(\w+_)\$',text):  # e.g. msg "choice_$i"
    used|={k for k in en if k.startswith(prefix)}
  self.assertEqual(used-en,set())
  self.assertEqual(en-used,set(),'unused texts')
 def run_gui(self,desktop,args):
  """hp200-calibrate-gui with fake dialog tools, pkexec and hp200-calibrate."""
  import subprocess,tempfile,os
  root=Path(__file__).resolve().parents[1]
  d=Path(tempfile.mkdtemp());log=d/'log'
  fake={'pkexec':'exec "$@"',
   'hp200-calibrate':'echo "ARGS $*" >> %s; for i in 0 1; do echo "PROGRESS $i 2 600"; done; echo "PROGRESS 2 2"; echo Kalibrierung installiert'%log,
   'zenity':'echo "zenity $*" >> %s; case "$*" in *--forms*) echo "600 dpi";; *--progress*) cat >> %s;; esac'%(log,log),
   'kdialog':'for a; do case $a in --*) case $a in --title|--msgbox|--error|--combobox|--default|--yesno|--yes-label|--no-label|--progressbar);; *) exit 254;; esac;; esac; done; echo "kdialog $*" >> %s; case "$*" in *--combobox*) echo "1200 dpi";; *--progressbar*) echo "org.kde.kdialog-1 /ProgressDialog";; esac'%log,
   'qdbus6':'echo "qdbus $*" >> %s'%log}
  for name,body in fake.items():
   (d/name).write_text('#!/bin/bash\n'+body+'\n');(d/name).chmod(0o755)
  gui=(root/'scripts/hp200-calibrate-gui.in').read_text().replace('@DATADIR@',str(root)).replace('@BINDIR@',str(d))
  (d/'gui').write_text(gui)
  env=dict(os.environ,PATH=str(d)+':/usr/bin:/bin',XDG_CURRENT_DESKTOP=desktop,HP200_LANG='de')
  r=subprocess.run(['bash',str(d/'gui')]+args,env=env,capture_output=True,text=True,timeout=30)
  return r.returncode,log.read_text()
 def test_gui_zenity(self):
  rc,log=self.run_gui('GNOME',[])
  self.assertEqual(rc,0,log)
  self.assertIn('ARGS --yes --progress --lang=de 600',log)
  self.assertIn('zenity --info',log);self.assertIn('Kalibrierung installiert',log)
  self.assertIn('# Kalibrierung für 600 dpi läuft',log);self.assertIn('\n100\n',log)
 def test_gui_kdialog_preselected(self):
  rc,log=self.run_gui('KDE',['1200'])
  self.assertEqual(rc,0,log)
  self.assertIn('ARGS --yes --progress --lang=de 1200',log)
  self.assertNotIn('--combobox',log);self.assertIn('kdialog --title HP Scanjet 200 kalibrieren --msgbox',log)
  self.assertIn('qdbus org.kde.kdialog-1 /ProgressDialog close',log)

if __name__=='__main__':unittest.main()
