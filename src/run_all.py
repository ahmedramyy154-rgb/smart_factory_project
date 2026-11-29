import argparse
from pipeline import run_all
if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--raw',default='smart_factory_data_v2')
    parser.add_argument('--output',default='outputs')
    parser.add_argument('--team',default=None)
    args=parser.parse_args()
    run_all(args.raw,args.output,args.team)
