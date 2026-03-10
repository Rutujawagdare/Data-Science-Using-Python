#!/usr/bin/env python3
# compact 360-line version
import os, sys, time, shutil, queue, sqlite3, threading as th, datetime as dt
from typing import List, Optional, Tuple
import psutil, tkinter as tk
from tkinter import ttk, messagebox, filedialog
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileCreatedEvent, FileModifiedEvent, FileDeletedEvent, FileMovedEvent

APP_TITLE="RansomSafe — Backup & Anti-Ransomware"
DB_FILE="ransom_safe.sqlite3"
DEFAULT_BACKUP_ROOT=os.path.join(os.path.expanduser("~"),"RansomSafe_Backups")
DEFAULT_DIRS=[os.path.join(os.path.expanduser("~"),"Documents")]

WINDOW_SECONDS=15
THRESHOLD_EVENTS=40
TOP_WRITERS_TO_QUARANTINE=3
BASELINE_SCAN_INTERVAL=60
PROCESS_SAMPLE_INTERVAL=1.0

def now_ts()->int: return int(time.time())
def ts_to_str(ts:int)->str: return dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")

def relpath_safe(path:str,root:str)->str:
    try: return os.path.relpath(path,root)
    except ValueError: return os.path.basename(path)

def ensure_dir(p:str)->None: os.makedirs(p,exist_ok=True)

def human_bytes(n:int)->str:
    for u in("B","KB","MB","GB","TB"):
        if n<1024: return f"{n:.1f} {u}"
        n/=1024.0
    return f"{n:.1f} PB"

def remove_sqlite_db(db_path:str=DB_FILE)->bool:
    removed=False
    for suf in ("","-wal","-shm"):
        p=db_path+suf
        try:
            if os.path.exists(p):
                os.remove(p); removed=True
        except Exception as e:
            print(f"[RansomSafe] Failed to remove {p}: {e}",file=sys.stderr)
    return removed

# ===============================================================
# DATABASE STORAGE
# ===============================================================
class Store:
    def __init__(self,path=DB_FILE): self.path=path; self._init()

    def _connect(self):
        conn=sqlite3.connect(self.path,timeout=10)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    def _init(self):
        conn=self._connect()
        with conn:
            conn.execute("CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT,ts INTEGER NOT NULL,kind TEXT NOT NULL,path TEXT,info TEXT)")
            conn.execute("CREATE TABLE IF NOT EXISTS quarantines(id INTEGER PRIMARY KEY AUTOINCREMENT,ts INTEGER NOT NULL,pid INTEGER,name TEXT,action TEXT)")
            conn.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,val TEXT)")
        conn.close()

    def log_event(self,kind:str,path:str="",info:str=""):
        conn=self._connect()
        with conn:
            conn.execute("INSERT INTO events(ts,kind,path,info) VALUES(?,?,?,?)",(now_ts(),kind,path,info))
        conn.close()

    def log_quarantine(self,pid:int,name:str,action:str):
        conn=self._connect()
        with conn:
            conn.execute("INSERT INTO quarantines(ts,pid,name,action) VALUES(?,?,?,?)",(now_ts(),pid,name,action))
        conn.close()

    def get_events(self,limit=500):
        conn=self._connect()
        cur=conn.cursor()
        cur.execute("SELECT ts,kind,path,info FROM events ORDER BY id DESC LIMIT ?",(limit,))
        rows=cur.fetchall()
        conn.close()
        return rows

    def get_quarantines(self,limit=200):
        conn=self._connect()
        cur=conn.cursor()
        cur.execute("SELECT ts,pid,name,action FROM quarantines ORDER BY id DESC LIMIT ?",(limit,))
        rows=cur.fetchall()
        conn.close()
        return rows

    def set_setting(self,key:str,val:str):
        conn=self._connect()
        with conn:
            conn.execute("INSERT INTO settings(key,val) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET val=excluded.val",(key,val))
        conn.close()

    def get_setting(self,key:str,default:str="")->str:
        conn=self._connect()
        cur=conn.cursor()
        cur.execute("SELECT val FROM settings WHERE key=?",(key,))
        row=cur.fetchone()
        conn.close()
        return row[0] if row else default

# ===============================================================
# BACKUPS
# ===============================================================
class BackupManager:
    def __init__(self,backup_root:str,watched_dirs:List[str],store:Store):
        self.backup_root=backup_root
        self.baseline_root=os.path.join(backup_root,"baseline")
        self.versions_root=os.path.join(backup_root,"versions")
        self.watched_dirs=watched_dirs
        self.store=store
        ensure_dir(self.baseline_root)
        ensure_dir(self.versions_root)

    def backup_baseline_if_needed(self,full_path:str):
        wd=self._find_dir_root(full_path)
        if not wd: return
        rel=relpath_safe(full_path,wd)
        dest=os.path.join(self.baseline_root,os.path.basename(wd),rel)
        if os.path.isfile(full_path) and not os.path.exists(dest):
            ensure_dir(os.path.dirname(dest))
            try:
                shutil.copy2(full_path,dest)
                self.store.log_event("baseline",full_path,f"baseline saved: {dest}")
            except Exception as e:
                self.store.log_event("baseline_error",full_path,str(e))

    def version_backup(self,full_path:str):
        wd=self._find_dir_root(full_path)
        if not wd or not os.path.isfile(full_path): return
        rel=relpath_safe(full_path,wd)
        ts=now_ts()
        dest=os.path.join(self.versions_root,os.path.basename(wd),f"{rel}.{ts}.bak")
        ensure_dir(os.path.dirname(dest))
        try:
            shutil.copy2(full_path,dest)
            self.store.log_event("backup",full_path,f"version saved: {dest}")
        except Exception as e:
            self.store.log_event("backup_error",full_path,str(e))

    def list_backups(self)->List[Tuple[str,int,str]]:
        res=[]
        for root,_,files in os.walk(self.versions_root):
            for f in files:
                if f.endswith(".bak"):
                    full=os.path.join(root,f)
                    try:
                        stem=f[:-4]
                        if "." in stem:
                            ts=int(stem.split(".")[-1])
                            orig_rel=stem[:-(len(str(ts))+1)]
                        else:
                            ts=0; orig_rel=stem
                        res.append((orig_rel,ts,full))
                    except Exception:
                        pass
        res.sort(key=lambda x:x[1],reverse=True)
        return res

    def restore_backup(self,backup_path:str,target_root_choice:Optional[str]=None)->Optional[str]:
        if not os.path.isfile(backup_path): return None
        name=os.path.basename(backup_path)[:-4]
        if "." in name:
            try:
                idx=name.rfind(".")
                int(name[idx+1:])
                orig_rel=name[:idx]
            except:
                orig_rel=name
        else:
            orig_rel=name
        root=target_root_choice if target_root_choice and os.path.isdir(target_root_choice) else next((d for d in self.watched_dirs if os.path.isdir(d)),None)
        if not root: return None
        dest=os.path.join(root,orig_rel)
        ensure_dir(os.path.dirname(dest))
        try:
            shutil.copy2(backup_path,dest)
            self.store.log_event("restore",dest,f"restored from {backup_path}")
            return dest
        except Exception as e:
            self.store.log_event("restore_error",dest,str(e))
            return None

    def _find_dir_root(self,full_path:str)->Optional[str]:
        for d in self.watched_dirs:
            try:
                common=os.path.commonpath([os.path.abspath(full_path),os.path.abspath(d)])
                if os.path.abspath(d)==common: return d
            except:
                pass
        return None

# ===============================================================
# PROCESS SAMPLING / QUARANTINE
# ===============================================================
class WriterSampler(th.Thread):
    def __init__(self,interval=PROCESS_SAMPLE_INTERVAL):
        super().__init__(daemon=True)
        self.interval=interval
        self.running=True
        self.last={}
        self.delta={}

    def run(self):
        while self.running:
            snap={}
            for p in psutil.process_iter(attrs=["pid","name","io_counters"]):
                try:
                    io=p.info.get("io_counters")
                    if io:
                        snap[p.info["pid"]]=(io.write_bytes, p.info.get("name") or f"PID {p.info['pid']}")
                except:
                    pass
            self.delta={pid:(max(0,w-self.last.get(pid,(w,name))[0]),name) for pid,(w,name) in snap.items()}
            self.last=snap
            time.sleep(self.interval)

    def get_top_writers(self,k=TOP_WRITERS_TO_QUARANTINE):
        items=[(pid,d,name) for pid,(d,name) in self.delta.items()]
        items.sort(key=lambda x:x[1],reverse=True)
        return items[:k]

class SpikeDetector:
    def __init__(self,window_seconds=WINDOW_SECONDS,threshold=THRESHOLD_EVENTS):
        self.window=window_seconds
        self.threshold=threshold
        self.times=[]

    def add_event(self,ts:Optional[int]=None)->bool:
        t=ts or now_ts()
        self.times.append(t)
        cutoff=t-self.window
        self.times=[x for x in self.times if x>=cutoff]
        return len(self.times)>=self.threshold

# ===============================================================
# WATCHDOG FS HANDLER
# ===============================================================
class FSHandler(FileSystemEventHandler):
    def __init__(self,app_q:queue.Queue,backups:BackupManager,spike:SpikeDetector,store:Store):
        super().__init__()
        self.q=app_q
        self.backups=backups
        self.spike=spike
        self.store=store

    def on_created(self,event):
        if isinstance(event,FileCreatedEvent) and not event.is_directory:
            self.backups.backup_baseline_if_needed(event.src_path)
            self.backups.version_backup(event.src_path)
            self._report("create",event.src_path)

    def on_modified(self,event):
        if isinstance(event,FileModifiedEvent) and not event.is_directory:
            self.backups.backup_baseline_if_needed(event.src_path)
            self.backups.version_backup(event.src_path)
            self._report("modify",event.src_path)

    def on_deleted(self,event):
        if isinstance(event,FileDeletedEvent) and not event.is_directory:
            self._report("delete",event.src_path)

    def on_moved(self,event):
        if isinstance(event,FileMovedEvent) and not event.is_directory:
            self._report("move",f"{event.src_path} -> {event.dest_path}")

    def _report(self,kind:str,path:str):
        self.store.log_event(kind,path,"")
        trig=self.spike.add_event()
        try:
            self.q.put_nowait(("fs_event",{"kind":kind,"path":path,"trigger":trig}))
        except queue.Full:
            pass

# ===============================================================
# GUARDIAN THREAD
# ===============================================================
class Guardian(th.Thread):
    def __init__(self,app_q:queue.Queue,store:Store,watched_dirs:List[str],backup_root:str,window_seconds=WINDOW_SECONDS,threshold=THRESHOLD_EVENTS):
        super().__init__(daemon=True)
        self.q=app_q
        self.store=store
        self.watched_dirs=watched_dirs
        self.backups=BackupManager(backup_root,watched_dirs,store)
        self.spike=SpikeDetector(window_seconds,threshold)
        self.observer=Observer()
        self.running=True
        self.sampler=WriterSampler()
        self.sampler.start()

    def run(self):
        for d in self.watched_dirs:
            if os.path.isdir(d):
                self.observer.schedule(FSHandler(self.q,self.backups,self.spike,self.store),d,recursive=True)
        self.observer.start()
        self.store.log_event("info","",f"Watching: {', '.join(self.watched_dirs)}; backups: {self.backups.backup_root}")
        try:
            while self.running:
                for d in self.watched_dirs:
                    for root,_,files in os.walk(d):
                        for f in files:
                            self.backups.backup_baseline_if_needed(os.path.join(root,f))
                time.sleep(BASELINE_SCAN_INTERVAL)
        except Exception as e:
            self.store.log_event("guardian_error","",str(e))
        finally:
            try:
                self.observer.stop()
                self.observer.join(timeout=3)
            except:
                pass

    def quarantine_top_writers(self,count=TOP_WRITERS_TO_QUARANTINE)->List[Tuple[int,str,int]]:
        suspects=[]
        for pid,delta,name in self.sampler.get_top_writers(count):
            if delta<=0: continue
            try:
                psutil.Process(pid).suspend()
                suspects.append((pid,name,delta))
                self.store.log_quarantine(pid,name,f"suspend ({human_bytes(delta)}/s)")
            except:
                pass
        if suspects:
            try:
                self.q.put_nowait(("quarantine",{"suspects":suspects}))
            except queue.Full:
                pass
        return suspects

    def resume_process(self,pid:int)->bool:
        try:
            psutil.Process(pid).resume()
            self.store.log_quarantine(pid,psutil.Process(pid).name(),"resume")
            return True
        except:
            return False

    def kill_process(self,pid:int)->bool:
        try:
            psutil.Process(pid).terminate()
            self.store.log_quarantine(pid,psutil.Process(pid).name(),"terminate")
            return True
        except:
            return False

    def stop(self): self.running=False

# ===============================================================
# MAIN APP (TKINTER)
# ===============================================================
class RansomSafeApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1100x740")
        self.minsize(980,640)

        self.queue=queue.Queue(maxsize=200)
        self.store=Store(DB_FILE)

        self.watched_dirs=self._load_watched_dirs()
        self.backup_root=self.store.get_setting("backup_root",DEFAULT_BACKUP_ROOT)
        self.window_seconds=int(self.store.get_setting("window_seconds",str(WINDOW_SECONDS)))
        self.threshold_events=int(self.store.get_setting("threshold_events",str(THRESHOLD_EVENTS)))

        self.guardian=Guardian(self.queue,self.store,self.watched_dirs,self.backup_root,self.window_seconds,self.threshold_events)
        self.guardian.start()

        self._build_ui()
        self._refresh_events()
        self._refresh_quarantine()
        self.after(800,self._tick)

    # ===================== UI BUILDING =====================
    def _build_ui(self):
        top=ttk.Frame(self,padding=(10,8))
        top.pack(fill="x")
        ttk.Label(top,text=APP_TITLE,font=("Segoe UI",16,"bold")).pack(side="left")
        ttk.Button(top,text="Force Quarantine (Top Writers)",command=self._force_quarantine).pack(side="left",padx=8)
        ttk.Button(top,text="Open Backup Folder",command=self._open_backup_root).pack(side="left",padx=8)
        ttk.Button(top,text="Quit",command=self._quit).pack(side="right")

        self.nb=ttk.Notebook(self)
        self.nb.pack(fill="both",expand=True)

        self.tab_dash=ttk.Frame(self.nb,padding=10)
        self.nb.add(self.tab_dash,text="Dashboard")
        self._build_dash(self.tab_dash)

        self.tab_events=ttk.Frame(self.nb,padding=10)
        self.nb.add(self.tab_events,text="Events")
        self._build_events(self.tab_events)

        self.tab_quar=ttk.Frame(self.nb,padding=10)
        self.nb.add(self.tab_quar,text="Quarantine")
        self._build_quarantine(self.tab_quar)

        self.tab_settings=ttk.Frame(self.nb,padding=10)
        self.nb.add(self.tab_settings,text="Settings")
        self._build_settings(self.tab_settings)

        self.tab_restore=ttk.Frame(self.nb,padding=10)
        self.nb.add(self.tab_restore,text="Restore")
        self._build_restore(self.tab_restore)

    # ------ Dashboard ------
    def _build_dash(self,parent):
        row1=ttk.Frame(parent); row1.pack(fill="x")
        self.lbl_status=ttk.Label(row1,text="Watching: "+", ".join(self.watched_dirs))
        self.lbl_status.pack(side="left")
        self.lbl_backup=ttk.Label(row1,text=f"Backups: {self.backup_root}")
        self.lbl_backup.pack(side="right")

        row2=ttk.Frame(parent); row2.pack(fill="x",pady=6)
        self.lbl_window=ttk.Label(row2,text=f"Spike Window: {self.window_seconds}s, Threshold: {self.threshold_events} events")
        self.lbl_window.pack(side="left")

        stats=ttk.LabelFrame(parent,text="Live Stats")
        stats.pack(fill="x",pady=(10,6))

        self.lbl_recent_events=ttk.Label(stats,text="Recent events (last 60s): 0")
        self.lbl_recent_events.pack(anchor="w",padx=6,pady=4)
        self.lbl_last_action=ttk.Label(stats,text="Last action: -")
        self.lbl_last_action.pack(anchor="w",padx=6,pady=4)

        info=ttk.LabelFrame(parent,text="How it works")
        info.pack(fill="x",pady=(10,6))
        ttk.Label(info,justify="left",
                  text="- Watches chosen folders for spikes in file changes.\n"
                       "- Keeps baseline and versioned backups.\n"
                       "- On a spike, suspends top disk-writer processes.\n"
                       "- Manage processes in Quarantine tab.\n"
                       "- Restore previous versions in Restore tab."
                  ).pack(anchor="w",padx=6,pady=6)

    # ------ Events Tab ------
    def _build_events(self,parent):
        top=ttk.Frame(parent); top.pack(fill="x")
        ttk.Button(top,text="Refresh",command=self._refresh_events).pack(side="left")
        ttk.Button(top,text="Export CSV",command=self._export_events_csv).pack(side="left",padx=6)

        cols=("time","kind","path","info")
        self.tree_events=ttk.Treeview(parent,columns=cols,show="headings",height=18)
        for c,w in zip(cols,(160,120,520,260)):
            self.tree_events.heading(c,text=c.upper())
            self.tree_events.column(c,width=w,anchor="w")
        self.tree_events.pack(fill="both",expand=True,pady=(8,0))

    # ------ Quarantine Tab ------
    def _build_quarantine(self,parent):
        top=ttk.Frame(parent); top.pack(fill="x")
        ttk.Button(top,text="Refresh",command=self._refresh_quarantine).pack(side="left")
        ttk.Button(top,text="Resume Selected",command=self._resume_selected).pack(side="left",padx=6)
        ttk.Button(top,text="Terminate Selected",command=self._kill_selected).pack(side="left",padx=6)

        cols=("time","pid","name","action")
        self.tree_quar=ttk.Treeview(parent,columns=cols,show="headings",height=16)
        for c,w in zip(cols,(160,100,360,260)):
            self.tree_quar.heading(c,text=c.upper())
            self.tree_quar.column(c,width=w,anchor="w")
        self.tree_quar.pack(fill="both",expand=True,pady=(8,0))

    # ------ Settings Tab ------
    def _build_settings(self,parent):
        frm=ttk.Frame(parent); frm.pack(fill="both",expand=True)
        row1=ttk.Frame(frm); row1.pack(fill="x",pady=4)
        ttk.Label(row1,text="Watched folders:").pack(side="left")
        self.list_dirs=tk.Listbox(row1,height=6,selectmode="extended")
        self.list_dirs.pack(side="left",fill="x",expand=True,padx=6)
        for d in self.watched_dirs: self.list_dirs.insert("end",d)

        btns=ttk.Frame(row1); btns.pack(side="left",padx=6)
        ttk.Button(btns,text="Add",command=self._add_dir).pack(fill="x")
        ttk.Button(btns,text="Remove",command=self._remove_dir).pack(fill="x",pady=4)

        row2=ttk.Frame(frm); row2.pack(fill="x",pady=4)
        ttk.Label(row2,text="Backup root:").pack(side="left")
        self.var_backup=tk.StringVar(value=self.backup_root)
        ttk.Entry(row2,textvariable=self.var_backup,width=60).pack(side="left",padx=6)
        ttk.Button(row2,text="Browse",command=self._pick_backup_root).pack(side="left")

        row3=ttk.Frame(frm); row3.pack(fill="x",pady=4)
        ttk.Label(row3,text="Spike window (s):").pack(side="left")
        self.var_window=tk.StringVar(value=str(self.window_seconds))
        ttk.Entry(row3,textvariable=self.var_window,width=8).pack(side="left",padx=6)
        ttk.Label(row3,text="Threshold (events):").pack(side="left")
        self.var_thresh=tk.StringVar(value=str(self.threshold_events))
        ttk.Entry(row3,textvariable=self.var_thresh,width=8).pack(side="left",padx=6)
        ttk.Button(row3,text="Save Settings",command=self._save_settings).pack(side="left",padx=10)

        ttk.Label(frm,text="Tip: The app also performs periodic baseline backups of newly discovered files.",foreground="#666").pack(anchor="w",pady=(10,0))

    # ------ Restore Tab ------
    def _build_restore(self,parent):
        top=ttk.Frame(parent); top.pack(fill="x")
        ttk.Button(top,text="Refresh",command=self._refresh_restore).pack(side="left")
        ttk.Button(top,text="Restore Selected",command=self._restore_selected).pack(side="left",padx=6)
        ttk.Label(top,text="Target root (optional):").pack(side="left",padx=(12,4))
        self.var_restore_root=tk.StringVar(value="")
        ttk.Entry(top,textvariable=self.var_restore_root,width=40).pack(side="left")
        ttk.Button(top,text="Browse",command=self._pick_restore_root).pack(side="left",padx=4)

        cols=("original_rel","time","backup_path")
        self.tree_restore=ttk.Treeview(parent,columns=cols,show="headings",height=18)
        for c,w in zip(cols,(360,160,560)):
            self.tree_restore.heading(c,text=c.upper())
            self.tree_restore.column(c,width=w,anchor="w")
        self.tree_restore.pack(fill="both",expand=True,pady=(8,0))

    # ==========================================================
    # BUTTON ACTIONS (FIXED INDENTATION STARTS HERE)
    # ==========================================================
    def _force_quarantine(self):
        suspects=self.guardian.quarantine_top_writers()
        if suspects:
            msg="Suspended processes:\n"+"\n".join([f"{pid}  {name}  ({human_bytes(delta)}/s)" for pid,name,delta in suspects])
            messagebox.showwarning("Quarantine",msg)
            self._refresh_quarantine()
        else:
            messagebox.showinfo("Quarantine","No high disk-writer processes detected right now.")

    def _open_backup_root(self):
        path=self.guardian.backups.backup_root
        try:
            if sys.platform.startswith("win"): os.startfile(path)
            elif sys.platform=="darwin": os.system(f'open "{path}"')
            else: os.system(f'xdg-open "{path}"')
        except:
            messagebox.showerror("Open",f"Could not open:\n{path}")

    def _refresh_events(self):
        rows=self.store.get_events()
        self.tree_events.delete(*self.tree_events.get_children())
        cutoff=now_ts()-60
        recent=0
        for ts,kind,path,info in rows:
            if ts>=cutoff: recent+=1
            self.tree_events.insert("", "end", values=(ts_to_str(ts),kind,path or "-",info or ""))
        self.lbl_recent_events.config(text=f"Recent events (last 60s): {recent}")

    def _export_events_csv(self):
        path=filedialog.asksaveasfilename(defaultextension=".csv",filetypes=[("CSV","*.csv")])
        if not path: return
        rows=self.store.get_events(5000)
        try:
            import csv
            with open(path,"w",newline="",encoding="utf-8") as f:
                w=csv.writer(f)
                w.writerow(["time","kind","path","info"])
                for ts,kind,p,info in rows:
                    w.writerow([ts_to_str(ts),kind,p,info])
            messagebox.showinfo("Export",f"Saved:\n{path}")
        except Exception as e:
            messagebox.showerror("Export",f"Failed:\n{e}")

    def _refresh_quarantine(self):
        rows=self.store.get_quarantines()
        self.tree_quar.delete(*self.tree_quar.get_children())
        for ts,pid,name,action in rows:
            self.tree_quar.insert("", "end", iid=str(pid)+":"+str(ts),
                                  values=(ts_to_str(ts),pid or "-",name or "-",action or "-"))

    def _resume_selected(self):
        sel=self.tree_quar.selection()
        if not sel: return
        pids={int(self.tree_quar.item(i)["values"][1]) for i in sel if str(self.tree_quar.item(i)["values"][1]).isdigit()}
        ok=fail=0
        for pid in pids:
            if self.guardian.resume_process(pid): ok+=1
            else: fail+=1
        self._refresh_quarantine()
        messagebox.showinfo("Resume",f"Resumed: {ok}, Failed: {fail}")

    def _kill_selected(self):
        sel=self.tree_quar.selection()
        if not sel: return
        if not messagebox.askyesno("Terminate","Terminate selected process(es)?"): return
        pids={int(self.tree_quar.item(i)["values"][1]) for i in sel if str(self.tree_quar.item(i)["values"][1]).isdigit()}
        ok=fail=0
        for pid in pids:
            if self.guardian.kill_process(pid): ok+=1
            else: fail+=1
        self._refresh_quarantine()
        messagebox.showinfo("Terminate",f"Terminated: {ok}, Failed: {fail}")

    def _add_dir(self):
        d=filedialog.askdirectory()
        if not d: return
        if d not in self.watched_dirs:
            self.watched_dirs.append(d)
            self.list_dirs.insert("end",d)
            self.store.log_event("watch_add",d,"")
            messagebox.showinfo("Watch",f"Added folder:\n{d}\n\nRestart app to apply.")

    def _remove_dir(self):
        sel=list(self.list_dirs.curselection())
        sel.reverse()
        removed=[]
        for i in sel:
            removed.append(self.list_dirs.get(i))
            self.list_dirs.delete(i)
        if removed:
            for d in removed:
                if d in self.watched_dirs:
                    self.watched_dirs.remove(d)
            self.store.log_event("watch_remove",", ".join(removed),"")
            messagebox.showinfo("Watch","Removed:\n"+"\n".join(removed)+"\n\nRestart app to apply.")

    def _pick_backup_root(self):
        d=filedialog.askdirectory()
        if d:
            self.var_backup.set(d)

    def _save_settings(self):
        try:
            w=int(self.var_window.get())
            t=int(self.var_thresh.get())
            self.window_seconds=w
            self.threshold_events=t
            self.store.set_setting("window_seconds",str(w))
            self.store.set_setting("threshold_events",str(t))
            self.backup_root=self.var_backup.get().strip() or self.backup_root
            self.store.set_setting("backup_root",self.backup_root)
            new_dirs=list(self.list_dirs.get(0,"end"))
            self.store.set_setting("watched_dirs","|".join(new_dirs))
            messagebox.showinfo("Settings","Saved. Restart app to apply watcher changes.")
            self.lbl_window.config(text=f"Spike Window: {self.window_seconds}s, Threshold: {self.threshold_events} events")
            self.lbl_backup.config(text=f"Backups: {self.backup_root}")
        except Exception as e:
            messagebox.showerror("Settings",f"Failed:\n{e}")

    def _load_watched_dirs(self)->List[str]:
        saved=self.store.get_setting("watched_dirs","")
        if saved:
            dirs=[d for d in saved.split("|") if d.strip()]
            return dirs or DEFAULT_DIRS
        return DEFAULT_DIRS

    def _refresh_restore(self):
        backups=self.guardian.backups.list_backups()
        self.tree_restore.delete(*self.tree_restore.get_children())
        for orig_rel,ts,full in backups[:2000]:
            self.tree_restore.insert("", "end", values=(orig_rel,ts_to_str(ts),full))

    def _restore_selected(self):
        sel=self.tree_restore.selection()
        if not sel: return
        target_root=self.var_restore_root.get().strip() or None
        ok=fail=0
        for iid in sel:
            backup_path=self.tree_restore.item(iid)["values"][2]
            dest=self.guardian.backups.restore_backup(backup_path,target_root)
            if dest: ok+=1
            else: fail+=1
        self._refresh_events()
        messagebox.showinfo("Restore",f"Restored: {ok}, Failed: {fail}")

    def _pick_restore_root(self):
        d=filedialog.askdirectory()
        if d:
            self.var_restore_root.set(d)

    def _tick(self):
        last_action=None
        try:
            while True:
                msg,payload=self.queue.get_nowait()
                if msg=="fs_event" and payload.get("trigger"):
                    suspects=self.guardian.quarantine_top_writers()
                    if suspects:
                        last_action=f"Quarantined {len(suspects)} process(es)."
                        messagebox.showwarning("RansomSafe Alert","Spike detected! Suspended top disk writers.\nCheck Quarantine and Events tabs.")
                elif msg=="quarantine":
                    last_action=f"Quarantined {len(payload.get('suspects',[]))} process(es)."
        except queue.Empty:
            pass
        if last_action:
            self.lbl_last_action.config(text=f"Last action: {last_action}")
        self._refresh_events()
        self.after(800,self._tick)

    def _quit(self):
        try: self.guardian.stop()
        except: pass
        self.destroy()

# ===============================================================
# BOOTSTRAP
# ===============================================================
if __name__=="__main__":
    args=set(a.lower() for a in sys.argv[1:])
    if "--remove-db" in args or "--reset-db" in args:
        removed=remove_sqlite_db(DB_FILE)
        print(f"[RansomSafe] {'Removed DB files.' if removed else 'No DB files found to remove.'}")
        sys.exit(0)
    if "--remove-db-and-run" in args:
        removed=remove_sqlite_db(DB_FILE)
        print(f"[RansomSafe] {'Removed DB files.' if removed else 'No DB files found to remove.'}")

    app=RansomSafeApp()
    app.mainloop()
