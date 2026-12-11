"""SweepSlate command-line entry point."""
import sys

from .commands import actions, parser
from .http import serve
from .storage import canonical


def main(argv=None):
    args = vars(parser().parse_args(argv))
    room, action = args.pop('room'), args.pop('command')
    try:
        if action == 'serve':
            serve(room, args['port'])
        else:
            print(canonical(actions(room)[action](*args.values())))
    except (ValueError, OSError) as error:
        print(canonical({'error': str(error)}), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
