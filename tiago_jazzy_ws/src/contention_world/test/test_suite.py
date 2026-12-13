"""The trial suite's bookkeeping and charts: run order, one results row per trial, the
summary, and the charts drawn from the rows."""

import csv
import importlib.machinery
import importlib.util
from pathlib import Path
import sys

import pytest


def load(name):
    path = Path(__file__).resolve().parents[1] / 'scripts' / name
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
suite = load('run_suite')
plot = load('plot_suite')


def test_policies_alternate_and_clear_trials_use_one_hallway_and_box():
    plan = suite.variants(
        ['obstacle', 'clear'], [1, 2], [1.55, 0.6], [0.3], [16.0], ['equal', 'hazard'], 2
    )
    assert [(v['scenario'], v['hallway'], v['box_ahead_m'], v['policy']) for v in plan[:4]] == [
        ('obstacle', 1, 1.55, 'equal'),
        ('obstacle', 1, 1.55, 'hazard'),
        ('obstacle', 1, 0.6, 'equal'),
        ('obstacle', 1, 0.6, 'hazard'),
    ]
    assert [(v['scenario'], v['hallway']) for v in plan[8:10]] == [('clear', 1), ('clear', 1)]
    assert len(plan) == 20 and plan[-1]['repeat'] == 2


def test_the_box_distance_sets_where_the_robot_triggers_it():
    # The box's near face is at 5.8 m and the laser 0.252 m ahead of the robot's centre.
    assert suite.trigger_x(1.0) == pytest.approx(4.548)
    assert suite.trigger_x(suite.DEFAULT_BOX_AHEAD) == pytest.approx(4.0, abs=0.01)


def drive(record):
    """A trial as the suite sees it: status messages, the clock, positions, CPU samples."""
    record.clock(0.5)
    record.sample({'time': 105.0, 'system': 99.0})  # before the robots are let go
    record.status('WAITING: holding both robots', wall=100.0)
    record.clock(2.0)
    record.status('RUNNING: obstacle (selected hallway 1)', wall=110.0)
    record.sample({'time': 110.6, 'system': 99.0})  # its second began before RUNNING
    for stamp, core in ((112.0, 40.0), (112.0, 40.0), (113.2, 60.0)):  # read twice: kept once
        record.sample(
            {
                'time': stamp,
                'system': 70.0,
                'robots': {'tiago1': 9.0, 'tiago2': 7.0},
                'cpu': {'id': 3, 'total': 95.0, 'robots': {'tiago1': core, 'tiago2': 35.0}},
            }
        )
    record.position('tiago1', 4.75)
    record.clock(12.0)
    record.status('PASS: both robots reached their trial stopping conditions', wall=160.0)
    record.sample({'time': 161.0, 'system': 1.0})  # after the result


VARIANT = {
    'repeat': 1,
    'scenario': 'obstacle',
    'hallway': 1,
    'box_ahead_m': 1.55,
    'speed_mps': 0.3,
    'load_ms': 16.0,
    'policy': 'hazard',
}


def test_a_passed_obstacle_trial_becomes_one_row():
    record = suite.TrialRecord()
    drive(record)
    assert record.real_time_factor() == pytest.approx(0.2)  # 10 s sim in 50 s real
    assert len(record.samples) == 2
    reaction = {
        'reaction_sim': 0.01,
        'reaction_real': 0.0152,
        'delivery_real': 0.0004,
        'seen_gap': 0.95,
        'rest_gap': 0.79,
        'driving': False,
    }
    row = suite.make_row(1, VARIANT, record, reaction, '3', 0, 2, 180.2, 'trial-001.log')
    assert set(row) == set(suite.FIELDS)
    assert row['result'].startswith('PASS') and row['cpu'] == '3' and row['attempts'] == 2
    assert row['reaction_real_ms'] == pytest.approx(15.2)
    assert row['reaction_sim_ms'] == pytest.approx(10.0)
    assert row['reaction_distance_m'] is None  # no ground-truth samples at scan/command
    assert row['rest_gap_m'] == 0.79
    assert row['true_gap_m'] == pytest.approx(5.8 - (4.75 + 0.252))  # box face minus laser
    assert row['cpu_system_pct'] == 70.0 and row['cpu_robot_pct'] == 9.0
    assert row['core_robot_pct'] == 50.0 and row['core_other_pct'] == 35.0


def test_a_trial_that_never_reported_is_a_failure_with_blank_measurements():
    record = suite.TrialRecord()
    variant = {**VARIANT, 'hallway': 2, 'policy': 'equal'}
    row = suite.make_row(2, variant, record, None, '3', None, 1, 900.0, 'trial-002.log')
    assert row['result'].startswith('FAIL: no result')
    assert row['reaction_real_ms'] is None and row['reaction_distance_m'] is None
    assert row['true_gap_m'] is None and row['real_time_factor'] is None
    assert row['cpu_system_pct'] is None
    exited = suite.make_row(3, variant, record, None, '3', 1, 1, 30.0, 'trial-003.log')
    assert exited['result'] == 'FAIL: launch ended with code 1 before the trial reported'


def test_only_a_simulation_that_failed_to_start_is_run_again():
    spawner = '[ERROR] [tiago1.spawner]: Failed to activate controller : joint_state_broadcaster'
    assert suite.startup_failed(spawner, 'FAIL: trial timeout or missing odometry')
    assert suite.startup_failed('', 'FAIL: startup timeout')
    assert not suite.startup_failed(spawner, 'PASS: both robots reached their trial stopping')
    assert not suite.startup_failed('', 'FAIL: collision with a trial wall or box')


def row(policy, result, reaction, load=16.0, true_gap=0.79):
    return {
        **VARIANT,
        'policy': policy,
        'load_ms': load,
        'result': result,
        'reaction_real_ms': reaction,
        'reaction_sim_ms': None if reaction is None else 10.0,
        'reaction_distance_m': None if reaction is None else 0.003,
        'true_gap_m': true_gap,
        'real_time_factor': 0.2,
        'core_robot_pct': 50.0,
        'core_other_pct': 30.0,
    }


def test_summary_averages_every_trial_whose_robot_reacted():
    rows = [
        row('equal', 'PASS', 50.0),
        row('equal', 'PASS', 54.0),
        row('equal', 'FAIL: collision with a trial wall or box', 70.0, true_gap=0.0),
        row('equal', 'FAIL: trial timeout', None, true_gap=4.55),  # never moved
        row('hazard', 'PASS', 15.0),
    ]
    summary = {item['policy']: item for item in suite.summarize(rows)}
    equal = summary['equal']
    assert (equal['trials'], equal['passed'], equal['reacted']) == (4, 2, 3)
    assert equal['reaction_real_ms_mean'] == 58.0  # the collision counts; the stall doesn't
    assert equal['reaction_real_ms_median'] == 54.0 and equal['reaction_real_ms_max'] == 70.0
    assert equal['true_gap_m_mean'] == pytest.approx((0.79 + 0.79 + 0.0) / 3, abs=1e-4)
    assert summary['hazard']['reaction_real_ms_std'] is None  # one trial has no spread


def test_a_parameter_file_is_written_for_each_load_and_speed(tmp_path):
    yaml = pytest.importorskip('yaml')
    defaults = Path(__file__).resolve().parents[2] / 'contention_scheduler/config/demo.yaml'
    copy = suite.write_params(defaults, 8, 0.6, tmp_path)
    original = yaml.safe_load(defaults.read_text())['/**']['ros__parameters']
    changed = yaml.safe_load(copy.read_text())['/**']['ros__parameters']
    assert changed == {**original, 'synthetic_load_ms': 8.0, 'speed': 0.6}


def test_the_commit_is_read_even_without_git(tmp_path, monkeypatch):
    def no_git(*_args, **_kwargs):
        raise OSError('git is not installed')

    monkeypatch.setattr(suite.subprocess, 'run', no_git)
    (tmp_path / '.git/refs/heads').mkdir(parents=True)
    (tmp_path / '.git/HEAD').write_text('ref: refs/heads/two-tiagos\n')
    (tmp_path / '.git/refs/heads/two-tiagos').write_text('c1e0c50abcdef\n')
    assert suite.git_commit(tmp_path) == ('c1e0c50', None)


def test_results_go_to_the_repository_from_any_folder_inside_it(tmp_path):
    (tmp_path / '.git').mkdir()
    (tmp_path / 'tiago_jazzy_ws/src').mkdir(parents=True)
    assert suite.repository_root(tmp_path / 'tiago_jazzy_ws/src') == tmp_path


def write_trials(folder, rows):
    folder.mkdir()
    with open(folder / 'trials.csv', 'w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=suite.FIELDS, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def test_charts_compare_the_policies_under_the_same_conditions(tmp_path):
    rows = [
        row('equal', 'PASS: both robots reached their trial stopping conditions', 50.0),
        row('equal', 'FAIL: collision with a trial wall or box', 90.0, true_gap=0.02),
        row('hazard', 'PASS: both robots reached their trial stopping conditions', 15.0),
        row('hazard', 'FAIL: trial timeout', None, true_gap=4.55),
    ]  # never moved
    write_trials(tmp_path / 'run', rows)
    read = plot.read_rows([tmp_path / 'run'])
    ((title, trials),) = plot.conditions(read)  # one load in the run: the load isn't named
    assert 'Box trigger 1.55 m, 0.3 m/s' in title and len(trials) == 4
    assert plot.values(trials, 'equal', plot.reaction) == [50.0, 90.0]
    assert plot.values(trials, 'equal', plot.stopped_cm) == pytest.approx(
        [79.0]
    )  # collision is not a successful stop
    assert plot.values(trials, 'equal', plot.stopped_in_time) == [True, False]
    assert plot.values(trials, 'hazard', plot.stopped_in_time) == [
        True,
        False,
    ]  # a mission timeout is a failure


def test_several_loads_get_their_own_row_of_charts(tmp_path):
    rows = [row('equal', 'PASS', 50.0), row('equal', 'PASS', 60.0, load=19.0)]
    write_trials(tmp_path / 'run', rows)
    titles = [title for title, _ in plot.conditions(plot.read_rows([tmp_path / 'run']))]
    assert len(titles) == 2
    assert 'CPU work 16/20 ms' in titles[0] and 'CPU work 19/20 ms' in titles[1]


def test_charts_are_drawn(tmp_path):
    pytest.importorskip('matplotlib')
    rows = [row('equal', 'PASS', 50.0), row('hazard', 'FAIL: collision', 15.0, true_gap=0.0)]
    write_trials(tmp_path / 'run', rows)
    plot.draw(plot.read_rows([tmp_path / 'run']), tmp_path / 'run')
    assert (tmp_path / 'run/charts.png').stat().st_size > 0


def test_policy_order_is_counterbalanced_across_hallways_and_repeats():
    plan = suite.variants(['obstacle'], [1, 2], [2.8], [0.4], [48.0], ['equal', 'hazard'], 2)
    assert [item['policy'] for item in plan] == [
        'equal',
        'hazard',
        'hazard',
        'equal',
        'hazard',
        'equal',
        'equal',
        'hazard',
    ]


def test_observer_measures_travel_from_positions_not_requested_speed():
    from types import SimpleNamespace

    from suite_observer import StopObserver

    observer = StopObserver(0.5)
    observer.position(10.0, 5.0, 0.4)
    scan = SimpleNamespace(
        ranges=[0.4],
        angle_min=0.0,
        angle_increment=0.0,
        range_min=0.05,
        range_max=25.0,
        header=SimpleNamespace(stamp=SimpleNamespace(sec=10, nanosec=0)),
    )
    observer.scan(scan, 100.0)
    observer.position(10.02, 5.008, 0.4)
    observer.stop_command(10.01, 100.04)
    observer.position(11.0, 5.2, 0.0)
    observer.position(11.51, 5.2, 0.0)
    measured = observer.measurements()
    assert measured['reaction_distance_m'] == pytest.approx(0.004)
    assert measured['stopping_travel_m'] == pytest.approx(0.2)
    assert measured['actual_speed_mps'] == pytest.approx(0.4)
    assert measured['observer_reaction_real_ms'] == pytest.approx(40.0)
    assert measured['observer_rest_gap_m'] == pytest.approx(0.348)
    assert observer.interpolate(9.0) is None
    assert observer.interpolate(10.5) is None  # missing odometry, do not invent travel


def test_period_and_braking_settings_do_not_get_pooled(tmp_path):
    rows = [
        row('equal', 'PASS', 50.0),
        {**row('hazard', 'PASS', 20.0), 'load_period_ms': 60.0, 'stop_distance_m': 0.5},
    ]
    write_trials(tmp_path / 'run', rows)
    assert len(plot.conditions(plot.read_rows([tmp_path / 'run']))) == 2


def test_observer_handles_command_delivered_before_triggering_scan():
    from types import SimpleNamespace

    from suite_observer import StopObserver

    observer = StopObserver(0.5)
    observer.position(10.0, 5.0, 0.4)
    observer.stop_command(10.02, 100.04)
    scan = SimpleNamespace(
        ranges=[0.4],
        angle_min=0.0,
        angle_increment=0.0,
        range_min=0.05,
        range_max=25.0,
        header=SimpleNamespace(stamp=SimpleNamespace(sec=10, nanosec=0)),
    )
    observer.scan(scan, 100.0)
    assert observer.measurements()['observer_reaction_real_ms'] == pytest.approx(40.0)


def test_pooling_different_source_or_physics_versions_is_rejected(tmp_path):
    import json

    for folder, fingerprint in [('a', 'original'), ('b', 'changed')]:
        write_trials(tmp_path / folder, [row('equal', 'PASS', 50.0)])
        (tmp_path / folder / 'run.json').write_text(
            json.dumps({'source_sha256': {'base.urdf.xacro': fingerprint}})
        )
    with pytest.raises(ValueError, match='fingerprints'):
        plot.read_rows([tmp_path / 'a', tmp_path / 'b'])


def test_pass_status_with_failed_launch_does_not_count_as_pass():
    record = suite.TrialRecord()
    drive(record)
    result = suite.make_row(1, VARIANT, record, None, '3', 1, 1, 10.0, 'trial.log')
    assert result['result'].startswith('FAIL: launch exited')
