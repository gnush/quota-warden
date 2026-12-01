"""kubectl quotaextension list."""

import pytest

HEADER = ["NAME", "NAMESPACE", "EXPIRES", "STATUS"]


def test_list_prints_a_row_per_extension_sorted_by_namespace(run):
    result = run(
        "kubectl-quotaextension-list",
        env={
            "STUB_ROWS": "bob-ext-1\tbob\t2026-12-01\tApplied\n"
            "alice-ext-2\talice\t2026-11-09\tApplied\n"
            "alice-ext-1\talice\t2026-11-08\tApplied"
        },
    )
    assert result.returncode == 0, result.stderr
    assert result.table == [
        HEADER,
        ["alice-ext-1", "alice", "2026-11-08", "Applied"],
        ["alice-ext-2", "alice", "2026-11-09", "Applied"],
        ["bob-ext-1", "bob", "2026-12-01", "Applied"],
    ]


def test_list_filters_by_namespace(run):
    result = run(
        "kubectl-quotaextension-list",
        "-n",
        "alice",
        env={
            "STUB_ROWS": "alice-ext-1\talice\t2026-11-08\tApplied\n"
            "bob-ext-1\tbob\t2026-12-01\tApplied"
        },
    )
    assert [row[0] for row in result.table[1:]] == ["alice-ext-1"]


def test_list_shows_a_dash_before_the_first_sweep(run):
    result = run(
        "kubectl-quotaextension-list",
        env={"STUB_ROWS": "alice-ext-1\talice\t2026-11-08\t"},
    )
    assert result.table == [HEADER, ["alice-ext-1", "alice", "2026-11-08", "-"]]


def test_list_prints_a_column_per_key_any_extension_sets(run):
    result = run(
        "kubectl-quotaextension-list",
        env={
            "STUB_ROWS": "alice-ext-1\talice\t2026-11-08\tApplied\tmemory=8Gi\x1fcpu=4\x1f\n"
            "bob-ext-1\tbob\t2026-12-01\t\trequests.nvidia.com/gpu=1\x1f"
        },
    )
    assert result.returncode == 0, result.stderr
    assert result.table == [
        ["NAME", "NAMESPACE", "EXPIRES", "CPU", "MEMORY", "GPU", "STATUS"],
        ["alice-ext-1", "alice", "2026-11-08", "4", "8Gi", "-", "Applied"],
        ["bob-ext-1", "bob", "2026-12-01", "-", "-", "1", "-"],
    ]


def test_list_takes_columns_only_from_the_listed_extensions(run):
    result = run(
        "kubectl-quotaextension-list",
        "-n",
        "alice",
        env={
            "STUB_ROWS": "alice-ext-1\talice\t2026-11-08\tApplied\tcpu=4\x1f\n"
            "bob-ext-1\tbob\t2026-12-01\tApplied\tmemory=8Gi\x1f"
        },
    )
    assert result.table == [
        ["NAME", "NAMESPACE", "EXPIRES", "CPU", "STATUS"],
        ["alice-ext-1", "alice", "2026-11-08", "4", "Applied"],
    ]


@pytest.mark.parametrize(
    "key, header",
    [
        ("persistentvolumeclaims", "PVCS"),
        ("requests.nvidia.com/gpu", "GPU"),
        ("requests.nvidia.com/mig-1g.10gb", "MIG-1G.10GB"),
        ("requests.storage", "STORAGE"),
        ("limits.nvidia.com/gpu", "LIMITS.GPU"),
        ("count/pods", "PODS"),
    ],
)
def test_list_shortens_column_headers(run, key, header):
    result = run(
        "kubectl-quotaextension-list",
        env={"STUB_ROWS": f"alice-ext-1\talice\t2026-11-08\tApplied\t{key}=1\x1f"},
    )
    assert result.table[0] == ["NAME", "NAMESPACE", "EXPIRES", header, "STATUS"]


@pytest.mark.parametrize(
    "value, shown",
    [
        ("102270Gi", "99.9Ti"),
        ("1023700Gi", "999.7Ti"),
        ("2048Mi", "2Gi"),
        ("1536Mi", "1.5Gi"),
        ("512Mi", "512Mi"),
        ("1500G", "1.5T"),
        ("9982", "9982"),
        ("500m", "500m"),
        ("1.5Gi", "1.5Gi"),
    ],
)
def test_list_shows_quantities_in_the_largest_whole_unit(run, value, shown):
    result = run(
        "kubectl-quotaextension-list",
        env={"STUB_ROWS": f"alice-ext-1\talice\t2026-11-08\tApplied\tmemory={value}\x1f"},
    )
    assert result.table[1][3] == shown


def test_list_keeps_full_headers_for_keys_that_shorten_alike(run):
    result = run(
        "kubectl-quotaextension-list",
        env={
            "STUB_ROWS": "a-ext-1\ta\t2026-11-08\tApplied\trequests.nvidia.com/gpu=1\x1fcpu=2\x1f\n"
            "b-ext-1\tb\t2026-11-08\tApplied\trequests.amd.com/gpu=1\x1f"
            "requests.nvidia.com/gpu=1\x1f"
        },
    )
    assert result.table == [
        [
            "NAME",
            "NAMESPACE",
            "EXPIRES",
            "CPU",
            "REQUESTS.AMD.COM/GPU",
            "REQUESTS.NVIDIA.COM/GPU",
            "STATUS",
        ],
        ["a-ext-1", "a", "2026-11-08", "2", "-", "1", "Applied"],
        ["b-ext-1", "b", "2026-11-08", "-", "1", "1", "Applied"],
    ]


@pytest.mark.parametrize(
    "applied, valid, shown",
    [
        ("Applied", "InvalidValues", "Applied,InvalidValues"),
        ("InvalidExpirationDate", "InvalidExpirationDate", "InvalidExpirationDate"),
        ("Applied", "", "Applied"),
        ("", "InvalidValues", "-,InvalidValues"),
    ],
)
def test_list_adds_an_invalid_reason_to_status(run, applied, valid, shown):
    result = run(
        "kubectl-quotaextension-list",
        env={"STUB_ROWS": f"alice-ext-1\talice\t2026-11-08\t{applied}\tcpu=4\x1f\t{valid}"},
    )
    assert result.table[1][-1] == shown


def test_list_reports_an_empty_cluster(run):
    result = run("kubectl-quotaextension-list")
    assert result.returncode == 0
    assert result.stdout.strip() == "No QuotaExtensions"


def test_list_reports_an_empty_filtered_result(run):
    result = run(
        "kubectl-quotaextension-list",
        "-n",
        "carol",
        env={"STUB_ROWS": "alice-ext-1\talice\t2026-11-08\tApplied"},
    )
    assert result.returncode == 0
    assert "No QuotaExtensions for namespace 'carol'" in result.stdout


def test_list_passes_global_flags_through(run):
    result = run(
        "kubectl-quotaextension-list",
        "--context",
        "kind-test",
        env={"STUB_ROWS": "alice-ext-1\talice\t2026-11-08\tApplied"},
    )
    assert result.returncode == 0, result.stderr
    assert all("--context kind-test -n quota-warden" in line for line in result.args)


@pytest.mark.parametrize("args", [["alice"], ["-x"]])
def test_list_refuses_arguments_it_does_not_take(run, args):
    result = run("kubectl-quotaextension-list", *args)
    assert result.returncode == 1
    assert not result.args
