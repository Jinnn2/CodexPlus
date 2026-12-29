"""P8.1 scheduling decisions. No task execution or filesystem access."""
THRESHOLD = 120
LONG_KINDS = ('training', 'finetuning', 'batch_inference', 'evaluation', 'preprocessing')
KINDS = LONG_KINDS + ('build', 'download', 'test', 'other')
FIELDS = {
    'mode': dict(type='string', enum=['auto', 'foreground', 'background'],
                 description='默认 auto。仅按用户最新明确指令选择 foreground 或 background。'),
    'kind': dict(type='string', enum=list(KINDS),
                 description='按任务性质分类。evaluation 指全量评测，少量检查用 test。'),
    'estimated_seconds': dict(type='integer', minimum=0,
                              description='基于数据量或历史运行时间的预计秒数，未知时省略。'),
    'interactive': dict(type='boolean', description='是否需要交互输入、人工调试或终端。'),
    'needs_result': dict(type='boolean', description='下一步骤是否立即依赖本次输出。'),
}


def plan(args):
    mode = args.get('mode', 'auto')
    kind = args.get('kind', 'other')
    duration = args.get('estimated_seconds')
    if mode not in FIELDS['mode']['enum'] or kind not in KINDS:
        raise ValueError('不支持的执行模式或类别')
    if duration is not None and (type(duration) is not int or duration < 0):
        raise ValueError('预计耗时必须为非负整数秒')
    def answer(decision, reason):
        return dict(decision=decision, reason=reason, mode=mode, kind=kind,
                    estimated_seconds=duration, threshold_seconds=THRESHOLD)
    if mode == 'foreground':
        return answer('foreground', '用户指定前台')
    if args.get('interactive'):
        if mode == 'background':
            return answer('blocked', '后台进程不能接收交互输入，请先改为非交互命令')
        return answer('foreground', '操作需要交互')
    if mode == 'background':
        return answer('background', '用户指定后台')
    if args.get('needs_result'):
        return answer('foreground', '下一步骤立即依赖结果')
    if duration is not None:
        if duration >= THRESHOLD:
            return answer('background', '独立任务达到预计耗时阈值')
        return answer('foreground', '预计耗时低于阈值')
    if kind in LONG_KINDS:
        return answer('background', '未提供估时，按长任务类别处理')
    return answer('foreground', '常规任务无可靠长耗时依据')
