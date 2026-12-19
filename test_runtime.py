"""Trace these two Papyrus scripts from their actual compiled assembly with mocked native calls."""
import operator, re, shlex
from build_release import *

def assembly(pex):
    dst=pex.parent/'trace'
    dst.mkdir(exist_ok=True)
    subprocess.run([os.environ['YSMIR_CHAMP'],pex,'-p',dst,'-a',dst,'--no-debug-line'],check=True,stdout=subprocess.PIPE)
    data=(dst/(pex.stem+'.pas')).read_text('utf8')
    functions={}
    for name,body in re.findall(r'\.function (\w+)\s(.*?)\.endFunction',data,re.S):
        lines=[shlex.split(s.split(';',1)[0].strip(),posix=False) for s in body.split('.code')[-1].split('.endCode')[0].splitlines()]
        functions[name]=(re.findall(r'\.param (\w+) ',body),[s for s in lines if s])
    return functions

def invoke(functions,glob,native,name,*arguments):
    params,code=functions[name]
    loc=dict(zip(params,arguments,strict=True))
    def val(k):
        if k.startswith('"'): return k[1:-1]
        if k in ['None','True','False']: return {'None':None,'True':True,'False':False}[k]
        if re.match(r'^-?\d',k):return float(k) if '.' in k else int(k)
        if k in loc:return loc[k]
        return glob[k]
    labels={s[0].rstrip(':'):k for k,s in enumerate(code) if s[0].startswith('_label')}
    pc=count=0
    ops={'cmp_eq':operator.eq,'cmp_lt':operator.lt,'cmp_lte':operator.le,'cmp_gt':operator.gt,'iadd':operator.add,
         'fadd':operator.add,'fmul':operator.mul,'fsub':operator.sub}
    while pc<len(code):
        op,*a=code[pc];pc+=1
        count+=1
        assert count<5000
        if op=='return':return val(a[0])
        if op.startswith('_label'):continue
        if op.startswith('jmp'):
            if op=='jmp' or bool(val(a[0]))==(op=='jmpt'):pc=labels[a[-1]]
            continue
        dest=a[0]
        if op in ['cast','assign']: result=val(a[1])
        elif op=='not':result=not val(a[1])
        elif op in ops:result=ops[op](val(a[1]),val(a[2]))
        elif op=='propset':
            native(a[0],val(a[1]),val(a[2]))
            continue
        elif op=='propget':
            dest=a[2];result=native(a[0],val(a[1]))
        elif op in ('callmethod','callstatic'):
            if op=='callmethod': method,who,dest,*args=a;who=val(who)
            else:who,method,dest,*args=a
            args=list(map(val,args))
            if method in functions and who=='me':
                result=invoke(functions,glob,native,method,*args)
            else:result=native(method,who,*args)
        else:raise ValueError((op,a))
        (glob if dest in glob else loc)[dest]=result

def exchange_tests(pex):
    funcs=assembly(pex)
    cases=[]
    def case(title,choices=(),expected=(),who='player',**opts):
        glob={'self':'me','YSMR_InUse':opts.get('busy',False)}
        for part in ['Pages','NoSouls','Combat','Reward','Summit']:
            glob['::YSMR_'+part+'_var']=part
        if opts.get('book'):glob['::YSMR_Pages_var']=None
        history=[];souls=opts.get('souls',3);actions=[];buttons=iter(choices)
        def native(m,obj,*a):
            nonlocal souls
            if m=='GetPlayer':return 'player'
            if m=='GetLinkedRef':return 'book'
            if m=='OnActivate':assert obj=='book' and a==(who,);actions.append('book');return
            if m=='GetSize':return 7
            if m=='GetAt':return a[0]
            if m=='IsStageDone':assert a==(590,);return not opts.get('early')
            if m=='IsCompleted':return opts.get('completed',False)
            if m=='IsDisabled':return opts.get('disabled',False)
            if m=='IsDead':return opts.get('dead',False)
            if m=='GetDistance':return opts.get('distance',90)
            if m=='IsInCombat':return opts.get('combat') or (opts.get('interrupt') and len(history)>1)
            if m=='GetActorValue':assert a==('DragonSouls',);return souls
            if m=='Show':
                history.append(obj)
                if obj in ['NoSouls','Combat']:return 0
                if obj==1 or obj==6:assert a[0]==souls
                if obj in (2,3,4,5) and opts.get('lost'):souls=0
                return next(buttons)
            if m=='ModActorValue':
                assert obj=='player'
                if a[0]=='DragonSouls':
                    assert souls>=1 and a[1]==-1
                    souls-=1
                else:
                    assert a[1]==10
                    actions.append(a[0])
                return
            if m=='AddPerkPoints':assert a==(1,);actions.append('Perk');return
            if m=='Cast':assert obj=='Reward' and a==('player',None);return
            raise ValueError((m,obj,a))
        invoke(funcs,glob,native,'OnActivate',who)
        assert tuple(actions)==expected and next(buttons,None)==None and glob['YSMR_InUse']==opts.get('busy',False),title
        if not opts.get('lost') and not opts.get('book'):assert souls==opts.get('souls',3)-len(expected)
        cases.append(dict(case=title,pages=history,awards=actions,remaining=souls))
        return history
    for i,stat in enumerate(['Health','Magicka','Stamina','Perk']):
        assert case(stat,[i,1,0],(stat,),souls=1)==[1,2+i,6]
        assert case('cancel '+stat,[i,0,4])==[1,2+i,1]
    case('repeat',[0,1,1,3,1,0],('Health','Perk'),souls=2)
    case('empty after purchase',[1,1,1],('Magicka',),souls=1)
    case('normal book',book=True,expected=('book',))
    case('completed save',[3,1,0],('Perk',),early=True,completed=True)
    case('before defeat',early=True)
    case('no souls',souls=0)
    case('dead',dead=True)
    case('in combat',combat=True)
    case('distant',distance=600)
    case('disabled',disabled=True)
    case('blocked second activation',busy=True)
    case('follower',who='follower')
    case('leave',[4])
    case('close',[-1])
    case('lost last soul',[2,1],lost=True)
    case('combat after confirmation',[0,1],interrupt=True)
    return cases

def alias_tests(pex,academy):
    functions=assembly(pex)
    hits=0
    for mask in range(8):
        for recording in [-1,0,4] if academy else [-1]:
            g={'self':'me','fiveSeconds':False,'soulScaling':False,'soulHealing':False,
               'dragonsAbsorbed':None,'lastAbsorbed':0,'durnehviirQuest':'quest','durnehviirShout':'dur'}
            values={'Health':25,'Magicka':0,'Stamina':-20,'DragonSouls':40,'ShoutRecoveryMult':.8}
            result=[];count=9
            def native(m,obj,*a):
                if m=='GetFormFromFile':
                    if a[0] in [2554,2555,2556]:
                        assert a[1]==MAIN_NAME
                        return a[0]
                    return {114930:'absorbed',131031:'chants'}[a[0]]
                if m=='GetValueInt':return count if obj=='absorbed' else int(bool(mask&(1<<(obj-2554))))
                if m=='GetActorReference':return 'player'
                if m=='GetActorValue':return values[a[0]]
                if m=='GetActorValueMax':return 100
                if m=='IsDead':return False
                if m=='iRecordingSet':return recording
                if m in ('RestoreActorValue','RegisterForTrackedStatsEvent','UnregisterForTrackedStatsEvent','SetVoiceRecoveryTime','fSummonTime'):
                    result.append((m,*a));return
                raise ValueError((m,obj,a))
            invoke(functions,g,native,'BindDragonAbsorption')
            assert result==[(('Register' if mask&4 else 'Unregister')+'ForTrackedStatsEvent',)]
            result.clear()
            for count in [9,10,10]:
                invoke(functions,g,native,'OnTrackedStatsEvent','Dragon Souls Collected',count)
            assert result==([('RestoreActorValue',s,100-values[s]) for s in ('Health','Magicka','Stamina')] if mask&4 else [])
            result.clear()
            invoke(functions,g,native,'OnSpellCast','dur')
            assert result==([('SetVoiceRecoveryTime',4)] if mask&1 and recording<0 else [])+[('fSummonTime',2 if mask&2 else 1)],(result,mask)
            hits+=1
    return hits
