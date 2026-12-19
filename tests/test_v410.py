"""v4.10: dung luong nen khi dong cua so, xoa chuong campaign tam, name_cmpvals voi script CR-only,
upgrade trong vong lap duyet nguoi choi = chac chan."""
import os, sys, time, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


class TestShutdown410(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:
            import wc3_qt_gui  # noqa: F401
        except Exception as e:  # noqa: BLE001
            raise unittest.SkipTest("khong co PySide6: %s" % e)

    def test_close_stops_threads_and_cleans_campaign(self):
        import wc3_qt_gui as q
        from PySide6.QtCore import QThread
        app = q.make_app()
        sys.argv.append("--selftest-nodialog")
        self.addCleanup(sys.argv.remove, "--selftest-nodialog")
        win = q.MainWindow()
        win.show()

        class Slow(QThread):          # mo phong LoadWorker/AnalyzeWorker con chay khi dong
            def __init__(self, parent):
                super().__init__(parent)
                self.stopped = False

            def run(self):
                t = time.time()
                while time.time() - t < 1.5:
                    time.sleep(0.02)
                self.stopped = True

        class Stoppable(QThread):     # mo phong ScanWorker: scanner.stop() -> thoat som
            def __init__(self, parent):
                super().__init__(parent)
                import threading
                self.ev = threading.Event()
                me = self

                class Sc:
                    def stop(self, reason="user"):
                        me.ev.set()
                self.scanner = Sc()

            def run(self):
                self.ev.wait(30)

        a, b = Slow(win), Stoppable(win)
        a.start(); b.start()
        tmp = tempfile.mkdtemp()
        p = os.path.join(tmp, "chap.w3x")
        open(p, "wb").write(b"x")
        win._campaign_tmp = [p]
        app.processEvents()
        self.assertEqual(len(win.running_workers()), 2)
        t0 = time.time()
        win.close()
        self.assertFalse(a.isRunning())
        self.assertTrue(a.stopped)          # cho het viec, khong huy giua chung
        self.assertFalse(b.isRunning())
        self.assertLess(time.time() - t0, 10)
        self.assertEqual(q._ORPHAN_THREADS, [])
        self.assertFalse(os.path.exists(p))


class TestNameCmpCR410(unittest.TestCase):
    def test_cr_only_script_fast_and_same(self):
        from wc3tr import jassx
        body = ['function F takes nothing returns nothing',
                '    local string s = GetItemName(GetManipulatedItem())',
                '    if s == "-abc" then', '        call BJDebugMsg("x")', '    endif', 'endfunction']
        filler = ['    set udg_v[%d] = %d' % (i, i) for i in range(6000)]
        lf = "\n".join(filler + body + ['    if GetUnitName(u) == "-name" then', '    endif']) + "\n"
        cr = lf.replace("\n", "\r")
        res = []
        for j in (lf, cr):
            lits, _c, _t = jassx.analyse(j, "prose")
            for L in lits:
                if L.text in ("-abc", "-name"):
                    L.kind = "command"
            t = time.time()
            res.append(jassx.name_cmpvals(j, lits))
            self.assertLess(time.time() - t, 2.0)
        self.assertEqual(res[0], res[1])
        self.assertIn("-name", res[0])


class TestPerUnitLoop410(unittest.TestCase):
    def _sc(self, body):
        import wc3_craft as C
        j = "globals\nunit array udg_H\nendglobals\n" + body
        return C, j

    def test_player_loop_upgrade_high_slot_loop_not(self):
        import wc3_craft as C
        j = """globals
unit array udg_H
endglobals
function Up_Actions takes nothing returns nothing
    set ydul_1=1
    loop
        exitwhen ydul_1 > 4
        if ( ( UnitHasItemOfTypeBJ(udg_H[ydul_1], 'I001') == true ) ) then
            call RemoveItem(GetItemOfTypeFromUnitBJ(udg_H[ydul_1], 'I001'))
            call UnitAddItemByIdSwapped('I002', udg_H[ydul_1])
        endif
        set ydul_1=ydul_1 + 1
    endloop
endfunction
function Slot_Actions takes nothing returns nothing
    set bj_forLoopAIndex=1
    loop
        exitwhen bj_forLoopAIndex > 6
        if ( GetItemTypeId(UnitItemInSlotBJ(GetTriggerUnit(), bj_forLoopAIndex)) == 'I003' ) then
            call RemoveItem(UnitItemInSlotBJ(GetTriggerUnit(), bj_forLoopAIndex))
            call UnitAddItemByIdSwapped('I004', GetTriggerUnit())
        endif
        set bj_forLoopAIndex=bj_forLoopAIndex + 1
    endloop
endfunction
function InitTrig_Up takes nothing returns nothing
    set gg_trg_Up=CreateTrigger()
    call TriggerRegisterAnyUnitEventBJ(gg_trg_Up, EVENT_PLAYER_UNIT_DEATH)
    call TriggerAddAction(gg_trg_Up, function Up_Actions)
    set gg_trg_Slot=CreateTrigger()
    call TriggerRegisterAnyUnitEventBJ(gg_trg_Slot, EVENT_PLAYER_UNIT_USE_ITEM)
    call TriggerAddAction(gg_trg_Slot, function Slot_Actions)
endfunction
"""
        sc = C.Script(j) if hasattr(C, "Script") else None
        if sc is None:
            self.skipTest("khong co C.Script")
        recs, _plain = C.jass_recipes(sc, {"I001": "Kiem Lv1", "I002": "Kiem Lv2", "I003": "Giap Lv1", "I004": "Giap Lv2"})
        by = {list(r["results"])[0]: r for r in recs if r.get("results")}
        self.assertEqual(by["I002"]["conf"], "high")
        self.assertEqual(by["I002"]["ingredients"], {"I001": 1})
        if "I004" in by:
            self.assertNotEqual(by["I004"]["conf"], "high")


if __name__ == "__main__":
    unittest.main()


class TestItem3Fixes410(unittest.TestCase):
    """v4.10: ham boc doi ten (BJu/BJZ), xoa theo o -> nguyen lieu da kiem tra, bien cuc bo YDWE LoadItemHandle,
    UnitRemoveItemSwapped+RemoveItem = 1, ham tru N charge (XG_RemoveUnitItem), crosscheck khong bao mau thuan gia."""
    J = """globals
hashtable YDLOC=InitHashtable()
endglobals
function BJu takes unit bX,integer bY returns boolean
local integer Tf=0
if bY!=0 then
loop
if GetItemTypeId(UnitItemInSlot(bX,Tf))==bY then
return true
endif
set Tf=Tf+1
exitwhen Tf>=bj_MAX_INVENTORY
endloop
endif
return false
endfunction
function BJZ takes unit bX,integer bY returns item
local integer Tf=0
loop
set bZ=UnitItemInSlot(bX,Tf)
if GetItemTypeId(bZ)==bY then
return bZ
endif
set Tf=Tf+1
exitwhen Tf>=bj_MAX_INVENTORY
endloop
return null
endfunction
function XG_RemoveUnitItem takes unit u,integer it,integer n returns boolean
local integer i=0
local integer num=0
loop
exitwhen i>5 or num>=n
if GetItemTypeId(UnitItemInSlot(u,i))==it then
set num=num+GetItemCharges(UnitItemInSlot(u,i))
call RemoveItem(UnitItemInSlot(u,i))
endif
set i=i+1
endloop
return true
endfunction
function Shop_Actions takes nothing returns nothing
if BJu(GetTriggerUnit(),'I01B')==true and GetItemCharges(BJZ(GetTriggerUnit(),'mnst'))>=3 then
call RemoveItem(UnitItemInSlotBJ(GetTriggerUnit(),2))
call RemoveItem(UnitItemInSlotBJ(GetTriggerUnit(),1))
call UnitAddItemByIdSwapped('I07B',GetTriggerUnit())
endif
if BJu(GetTriggerUnit(),'I072')==true then
call RemoveItem(BJZ(GetTriggerUnit(),'I072'))
call UnitAddItemByIdSwapped('I073',GetTriggerUnit())
endif
endfunction
function Yd_Actions takes nothing returns nothing
if YDWEUnitHasItemOfTypeBJNull(LoadUnitHandle(YDLOC,GetHandleId(GetTriggeringTrigger()),$911D5DC2),'I0IY')==true and GetItemCharges(YDWEGetItemOfTypeFromUnitBJNull(LoadUnitHandle(YDLOC,GetHandleId(GetTriggeringTrigger()),$911D5DC2),'I03J'))>=10 then
call SaveItemHandle(YDLOC,GetHandleId(GetTriggeringTrigger()),$D14F34A9+1,YDWEGetItemOfTypeFromUnitBJNull(LoadUnitHandle(YDLOC,GetHandleId(GetTriggeringTrigger()),$911D5DC2),'I0IY'))
call SaveItemHandle(YDLOC,GetHandleId(GetTriggeringTrigger()),$D14F34A9+2,YDWEGetItemOfTypeFromUnitBJNull(LoadUnitHandle(YDLOC,GetHandleId(GetTriggeringTrigger()),$911D5DC2),'I03J'))
call SaveItemHandle(YDLOC,GetHandleId(GetTriggeringTrigger()),$D14F34A9+0,CreateItem('I0LL',0,0))
call UnitRemoveItemSwapped(LoadItemHandle(YDLOC,GetHandleId(GetTriggeringTrigger()),$D14F34A9+1),LoadUnitHandle(YDLOC,GetHandleId(GetTriggeringTrigger()),$911D5DC2))
call RemoveItem(LoadItemHandle(YDLOC,GetHandleId(GetTriggeringTrigger()),$D14F34A9+1))
call XG_RemoveUnitItem(LoadUnitHandle(YDLOC,GetHandleId(GetTriggeringTrigger()),$911D5DC2),GetItemTypeId(LoadItemHandle(YDLOC,GetHandleId(GetTriggeringTrigger()),$D14F34A9+2)),10)
endif
endfunction
function InitTrig_X takes nothing returns nothing
set t=CreateTrigger()
call TriggerRegisterAnyUnitEventBJ(t,EVENT_PLAYER_UNIT_SELL)
call TriggerAddAction(t,function Shop_Actions)
set t2=CreateTrigger()
call TriggerRegisterAnyUnitEventBJ(t2,EVENT_PLAYER_UNIT_PICKUP_ITEM)
call TriggerAddAction(t2,function Yd_Actions)
endfunction
"""

    def _recs(self):
        import wc3_craft as C
        sc = C.Script(self.J)
        recs, _ = C.jass_recipes(sc, {})
        return C, sc, {list(r["results"])[0]: r for r in recs if r.get("results")}

    def test_aliases_and_consume_detected(self):
        _C, sc, _ = self._recs()
        self.assertEqual(sc.aliases, {"BJu": "UnitHasItemOfTypeBJ", "BJZ": "GetItemOfTypeFromUnitBJ"})
        self.assertIn("XG_RemoveUnitItem", sc.consume)

    def test_slot_removal_maps_to_checked_items_with_charges(self):
        _C, _sc, by = self._recs()
        r = by["I07B"]
        self.assertEqual(r["ingredients"], {"I01B": 1, "mnst": 3})
        self.assertEqual(r["conf"], "medium")              # gia dinh vi tri o -> khong len high
        self.assertIn("ô", r["req"].get("other", ""))
        self.assertEqual(by["I073"]["ingredients"], {"I072": 1})   # BJZ(u,'I072') -> I072

    def test_ydwe_local_item_handles_and_consume(self):
        _C, _sc, by = self._recs()
        r = by["I0LL"]
        self.assertEqual(r["ingredients"], {"I0IY": 1, "I03J": 10})   # drop+destroy = 1; XG_RemoveUnitItem(...,10)
        self.assertEqual(r["conf"], "high")

    def test_crosscheck_dynamic_and_placeholder_not_conflict(self):
        import wc3_craft_ai as A

        class DB:
            recipes = [
                dict(result="R1", origin="backend", cat="dynamic", ingredients=[{"id": "?slot(1)", "name": "slot", "qty": 1}]),
                dict(result="R2", origin="backend", cat="combine", ingredients=[{"id": "A", "name": "A", "qty": 1}]),
            ]

            def name(self, i):
                return i

        def ai(res, ings):
            return dict(result=res, key="ai:" + res + str(ings), conf="high", ai_confidence=0.9,
                        ingredients=[{"id": i, "name": i, "qty": 1} for i in ings])
        rows = A.crosscheck(DB(), [ai("R1", ["X", "Y"]), ai("R2", ["A"]), ai("R2", ["B"]), ai("R2", ["~slot 1 level 8"])])
        st = sorted((r["result"], r["status"]) for r in rows)
        self.assertNotIn("CONFLICT", [s for _r, s in st])
        self.assertIn(("R2", "CONFIRMED"), st)
        rows = A.crosscheck(DB(), [ai("R2", ["B"])])     # backend cu the, AI khac va khong xac nhan -> van CONFLICT
        self.assertEqual([r["status"] for r in rows if r["result"] == "R2"], ["CONFLICT"])
