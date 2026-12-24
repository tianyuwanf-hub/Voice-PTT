"""Physical command policy. This file never opens a microphone or touches the OS on import."""
from stream import A_TAP,A_TOUCH,B_TOUCH,B_TRIPLE,SKY

class SendOnce:
    """Enter is allowed only after our own successful insertion at the unchanged target.
       The touch and completed single tap must belong to the same physical gesture.
    """
    def __init__(self):
        self.clear()
    def clear(self):
        self.target=None
        self.touch=0
        self.since=0
    def remember(self,target):
        self.clear()
        self.target=target
    def on(self,event,now,api,enabled):
        if not enabled or event.kind in (B_TOUCH,B_TRIPLE):
            self.clear()
            return None
        if event.kind==A_TOUCH:
            if self.target and api.snapshot()==self.target:
                self.touch=event.sid;self.since=now
            else:
                self.clear()
            return None
        if event.kind==A_TAP:
            target=self.target if self.touch==event.sid and 0<=now-self.since<1.0 else None
            self.clear()
            if target and api.enter_here(target):
                return '已单击 A，向原输入框发送了一次回车。'
            return '没有可发送的听写，或输入框已变化。没有按回车。'

class Controls:
    def __init__(self,api,insert,wake):
        self.send=SendOnce()
        self.api=api
        self.insert=insert
        self.wake=wake
        self.seen=[]
    def reset(self):
        self.send.clear()
        self.seen.clear()
    def command(self,e,now):
        uid=(e.sid,e.kind)
        if uid in self.seen:return None
        self.seen.append(uid)
        del self.seen[:-20]
        msg=self.send.on(e,now,self.api,self.insert)
        if e.kind!=B_TRIPLE:return msg
        on=e.route==SKY
        if not self.wake:
            return ('已打开' if on else '已关闭')+'接收器 B 通道。本模式不控制 Skydive。'
        try:
            if on:
                return self.api.open_skydive()
            return self.api.stop_skydive()
        except (OSError,RuntimeError) as err:
            return 'Skydive 控制未完成，请核对应用。'+str(err)[:100]

class Sections:
    """Accumulate transcript futures, not a growing in-memory recording."""
    def __init__(self):self.jobs=[]
    def submit(self,pool,model,pcm):
        if sum(not j.done() for j in self.jobs)>=3:
            return False
        self.jobs.append(pool.submit(model.decode,pcm))
        return True
    def done(self):
        return bool(self.jobs) and all(j.done() for j in self.jobs)
    def result(self):
        return ''.join(j.result() for j in self.jobs).strip()
    def cancel(self):
        for j in self.jobs:j.cancel()
        self.jobs.clear()
