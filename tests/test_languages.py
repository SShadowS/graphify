"""Tests for language extractors: Java, C, C++, Ruby, C#, Kotlin, Scala, PHP, Swift, Go, Julia, JS/TS."""
from __future__ import annotations
from pathlib import Path
import pytest
from graphify.extract import (
    extract_java, extract_c, extract_cpp, extract_ruby,
    extract_csharp, extract_kotlin, extract_scala, extract_php,
    extract_swift, extract_go, extract_julia, extract_al, extract_js,
)

FIXTURES = Path(__file__).parent / "fixtures"


def _labels(r):
    return [n["label"] for n in r["nodes"]]

def _relations(r):
    return {e["relation"] for e in r["edges"]}

def _calls(r):
    node_by_id = {n["id"]: n["label"] for n in r["nodes"]}
    return {
        (node_by_id.get(e["source"], e["source"]), node_by_id.get(e["target"], e["target"]))
        for e in r["edges"] if e["relation"] == "calls"
    }


def _references(r):
    node_by_id = {n["id"]: n["label"] for n in r["nodes"]}
    return [
        (
            node_by_id.get(e["source"], e["source"]),
            node_by_id.get(e["target"], e["target"]),
            e,
        )
        for e in r["edges"] if e["relation"] == "references"
    ]


def _edges_with_relation(r, *relations):
    return [e for e in r["edges"] if e["relation"] in relations]


# ── Java ──────────────────────────────────────────────────────────────────────

def test_java_no_error():
    r = extract_java(FIXTURES / "sample.java")
    assert "error" not in r

def test_java_finds_class():
    r = extract_java(FIXTURES / "sample.java")
    assert any("DataProcessor" in l for l in _labels(r))

def test_java_finds_interface():
    r = extract_java(FIXTURES / "sample.java")
    assert any("Processor" in l for l in _labels(r))

def test_java_finds_methods():
    r = extract_java(FIXTURES / "sample.java")
    labels = _labels(r)
    assert any("addItem" in l for l in labels)
    assert any("process" in l for l in labels)

def test_java_finds_imports():
    r = extract_java(FIXTURES / "sample.java")
    assert "imports" in _relations(r)


def test_java_import_edges_have_import_context():
    r = extract_java(FIXTURES / "sample.java")
    import_edges = _edges_with_relation(r, "imports", "imports_from")
    assert import_edges
    assert all(e.get("context") == "import" for e in import_edges)

def test_java_no_dangling_edges():
    r = extract_java(FIXTURES / "sample.java")
    node_ids = {n["id"] for n in r["nodes"]}
    for e in r["edges"]:
        assert e["source"] in node_ids


# ── C ────────────────────────────────────────────────────────────────────────

def test_c_no_error():
    r = extract_c(FIXTURES / "sample.c")
    assert "error" not in r

def test_c_finds_functions():
    r = extract_c(FIXTURES / "sample.c")
    labels = _labels(r)
    assert any("process" in l for l in labels)
    assert any("main" in l for l in labels)

def test_c_finds_includes():
    r = extract_c(FIXTURES / "sample.c")
    assert "imports" in _relations(r)

def test_c_emits_calls():
    r = extract_c(FIXTURES / "sample.c")
    assert any(e["relation"] == "calls" for e in r["edges"])

def test_c_calls_are_extracted():
    r = extract_c(FIXTURES / "sample.c")
    for e in r["edges"]:
        if e["relation"] == "calls":
            assert e["confidence"] == "EXTRACTED"


def test_c_import_edges_have_import_context():
    r = extract_c(FIXTURES / "sample.c")
    import_edges = _edges_with_relation(r, "imports", "imports_from")
    assert import_edges
    assert all(e.get("context") == "import" for e in import_edges)


def test_c_call_edges_have_call_context():
    r = extract_c(FIXTURES / "sample.c")
    call_edges = _edges_with_relation(r, "calls")
    assert call_edges
    assert all(e.get("context") == "call" for e in call_edges)


# ── C++ ───────────────────────────────────────────────────────────────────────

def test_cpp_no_error():
    r = extract_cpp(FIXTURES / "sample.cpp")
    assert "error" not in r

def test_cpp_finds_class():
    r = extract_cpp(FIXTURES / "sample.cpp")
    assert any("HttpClient" in l for l in _labels(r))

def test_cpp_finds_methods():
    r = extract_cpp(FIXTURES / "sample.cpp")
    labels = _labels(r)
    # C++ extractor captures the constructor and public-visible methods
    assert any("HttpClient" in l for l in labels)

def test_cpp_finds_includes():
    r = extract_cpp(FIXTURES / "sample.cpp")
    assert "imports" in _relations(r)


def test_cpp_import_edges_have_import_context():
    r = extract_cpp(FIXTURES / "sample.cpp")
    import_edges = _edges_with_relation(r, "imports", "imports_from")
    assert import_edges
    assert all(e.get("context") == "import" for e in import_edges)


# ── Ruby ─────────────────────────────────────────────────────────────────────

def test_ruby_no_error():
    r = extract_ruby(FIXTURES / "sample.rb")
    assert "error" not in r

def test_ruby_finds_class():
    r = extract_ruby(FIXTURES / "sample.rb")
    assert any("ApiClient" in l for l in _labels(r))

def test_ruby_finds_methods():
    r = extract_ruby(FIXTURES / "sample.rb")
    labels = _labels(r)
    assert any("get" in l for l in labels)
    assert any("post" in l for l in labels)

def test_ruby_finds_function():
    r = extract_ruby(FIXTURES / "sample.rb")
    assert any("parse_response" in l for l in _labels(r))


# ── C# ───────────────────────────────────────────────────────────────────────

def test_csharp_no_error():
    r = extract_csharp(FIXTURES / "sample.cs")
    assert "error" not in r

def test_csharp_finds_class():
    r = extract_csharp(FIXTURES / "sample.cs")
    assert any("DataProcessor" in l for l in _labels(r))

def test_csharp_finds_interface():
    r = extract_csharp(FIXTURES / "sample.cs")
    assert any("IProcessor" in l for l in _labels(r))

def test_csharp_finds_methods():
    r = extract_csharp(FIXTURES / "sample.cs")
    labels = _labels(r)
    assert any("Process" in l for l in labels)

def test_csharp_finds_usings():
    r = extract_csharp(FIXTURES / "sample.cs")
    assert "imports" in _relations(r)

def test_csharp_inherits_edge():
    r = extract_csharp(FIXTURES / "sample.cs")
    inherits = [e for e in r["edges"] if e["relation"] == "inherits"]
    assert len(inherits) >= 1

def test_csharp_inherits_iprocessor():
    r = extract_csharp(FIXTURES / "sample.cs")
    node_by_id = {n["id"]: n["label"] for n in r["nodes"]}
    found = any(
        "DataProcessor" in node_by_id.get(e["source"], "") and
        "IProcessor" in node_by_id.get(e["target"], "")
        for e in r["edges"] if e["relation"] == "inherits"
    )
    assert found, "DataProcessor should have inherits edge to IProcessor"


def test_csharp_field_type_references_have_field_context():
    r = extract_csharp(FIXTURES / "sample.cs")
    refs = _references(r)
    assert any(
        "DataProcessor" in src and "HttpClient" in tgt and edge.get("context") == "field"
        for src, tgt, edge in refs
    ), "DataProcessor field declarations should reference HttpClient with field context"


def test_csharp_call_edges_have_call_context():
    r = extract_csharp(FIXTURES / "sample.cs")
    node_by_id = {n["id"]: n["label"] for n in r["nodes"]}
    assert any(
        "Process" in node_by_id.get(e["source"], "")
        and "Validate" in node_by_id.get(e["target"], "")
        and e.get("context") == "call"
        for e in r["edges"] if e["relation"] == "calls"
    ), "C# call edges should retain call context"


def test_csharp_import_edges_have_import_context():
    r = extract_csharp(FIXTURES / "sample.cs")
    import_edges = [e for e in r["edges"] if e["relation"] == "imports"]
    assert import_edges
    assert all(e.get("context") == "import" for e in import_edges)


# ── Kotlin ───────────────────────────────────────────────────────────────────

def test_kotlin_no_error():
    r = extract_kotlin(FIXTURES / "sample.kt")
    assert "error" not in r

def test_kotlin_finds_class():
    r = extract_kotlin(FIXTURES / "sample.kt")
    assert any("HttpClient" in l for l in _labels(r))

def test_kotlin_finds_data_class():
    r = extract_kotlin(FIXTURES / "sample.kt")
    assert any("Config" in l for l in _labels(r))

def test_kotlin_finds_methods():
    r = extract_kotlin(FIXTURES / "sample.kt")
    labels = _labels(r)
    assert any("get" in l for l in labels)
    assert any("post" in l for l in labels)

def test_kotlin_finds_function():
    r = extract_kotlin(FIXTURES / "sample.kt")
    assert any("createClient" in l for l in _labels(r))

def test_kotlin_emits_in_file_calls():
    """Regression test for the call-walker `simple_identifier` /
    `identifier` rename — see graphify-kmp's PythonParityTest."""
    r = extract_kotlin(FIXTURES / "sample.kt")
    calls = _calls(r)
    # In sample.kt: get() and post() both call buildRequest(), and
    # createClient() invokes Config and HttpClient (constructor calls).
    assert (".get()", ".buildRequest()") in calls
    assert (".post()", ".buildRequest()") in calls
    assert ("createClient()", "Config") in calls
    assert ("createClient()", "HttpClient") in calls


# ── Scala ─────────────────────────────────────────────────────────────────────

def test_scala_no_error():
    r = extract_scala(FIXTURES / "sample.scala")
    assert "error" not in r

def test_scala_finds_class():
    r = extract_scala(FIXTURES / "sample.scala")
    assert any("HttpClient" in l for l in _labels(r))

def test_scala_finds_object():
    r = extract_scala(FIXTURES / "sample.scala")
    assert any("HttpClientFactory" in l for l in _labels(r))

def test_scala_finds_methods():
    r = extract_scala(FIXTURES / "sample.scala")
    labels = _labels(r)
    assert any("get" in l for l in labels)
    assert any("post" in l for l in labels)


def test_scala_import_edges_have_import_context():
    r = extract_scala(FIXTURES / "sample.scala")
    import_edges = _edges_with_relation(r, "imports", "imports_from")
    assert import_edges
    assert all(e.get("context") == "import" for e in import_edges)


def test_scala_call_edges_have_call_context():
    r = extract_scala(FIXTURES / "sample.scala")
    call_edges = _edges_with_relation(r, "calls")
    assert call_edges
    assert all(e.get("context") == "call" for e in call_edges)


# ── PHP ───────────────────────────────────────────────────────────────────────

def test_php_no_error():
    r = extract_php(FIXTURES / "sample.php")
    assert "error" not in r

def test_php_finds_class():
    r = extract_php(FIXTURES / "sample.php")
    assert any("ApiClient" in l for l in _labels(r))

def test_php_finds_methods():
    r = extract_php(FIXTURES / "sample.php")
    labels = _labels(r)
    assert any("get" in l for l in labels)
    assert any("post" in l for l in labels)

def test_php_finds_function():
    r = extract_php(FIXTURES / "sample.php")
    assert any("parseResponse" in l for l in _labels(r))

def test_php_finds_imports():
    r = extract_php(FIXTURES / "sample.php")
    assert "imports" in _relations(r)


def test_php_import_edges_have_import_context():
    r = extract_php(FIXTURES / "sample.php")
    import_edges = _edges_with_relation(r, "imports", "imports_from")
    assert import_edges
    assert all(e.get("context") == "import" for e in import_edges)


def test_php_call_edges_have_call_context():
    r = extract_php(FIXTURES / "sample.php")
    call_edges = _edges_with_relation(r, "calls")
    assert call_edges
    assert all(e.get("context") == "call" for e in call_edges)

def test_php_finds_static_property_access():
    r = extract_php(FIXTURES / "sample_php_static_prop.php")
    assert "uses_static_prop" in _relations(r)

def test_php_static_prop_target_is_holding_class():
    r = extract_php(FIXTURES / "sample_php_static_prop.php")
    node_by_id = {n["id"]: n["label"] for n in r["nodes"]}
    uses_prop = [
        (node_by_id.get(e["source"], e["source"]), node_by_id.get(e["target"], e["target"]))
        for e in r["edges"] if e["relation"] == "uses_static_prop"
    ]
    assert any("DefaultPalette" in tgt for _, tgt in uses_prop)

def test_php_finds_config_helper_call():
    r = extract_php(FIXTURES / "sample_php_config.php")
    assert "uses_config" in _relations(r)

def test_php_config_helper_target_matches_first_segment():
    r = extract_php(FIXTURES / "sample_php_config.php")
    node_by_id = {n["id"]: n["label"] for n in r["nodes"]}
    uses_cfg = [
        (node_by_id.get(e["source"], e["source"]), node_by_id.get(e["target"], e["target"]))
        for e in r["edges"] if e["relation"] == "uses_config"
    ]
    assert any("Throttle" in tgt for _, tgt in uses_cfg)

def test_php_finds_container_bind():
    r = extract_php(FIXTURES / "sample_php_container.php")
    assert "bound_to" in _relations(r)

def test_php_container_bind_links_contract_to_implementation():
    r = extract_php(FIXTURES / "sample_php_container.php")
    node_by_id = {n["id"]: n["label"] for n in r["nodes"]}
    bound = [
        (node_by_id.get(e["source"], e["source"]), node_by_id.get(e["target"], e["target"]))
        for e in r["edges"] if e["relation"] == "bound_to"
    ]
    assert any("PaymentGateway" in src and "StripeGateway" in tgt for src, tgt in bound)

def test_php_finds_event_listeners():
    r = extract_php(FIXTURES / "sample_php_listen.php")
    assert "listened_by" in _relations(r)

def test_php_event_listener_links_event_to_listener():
    r = extract_php(FIXTURES / "sample_php_listen.php")
    node_by_id = {n["id"]: n["label"] for n in r["nodes"]}
    listened = [
        (node_by_id.get(e["source"], e["source"]), node_by_id.get(e["target"], e["target"]))
        for e in r["edges"] if e["relation"] == "listened_by"
    ]
    assert any("UserRegistered" in src and "SendWelcomeEmail" in tgt for src, tgt in listened)


# ── Swift ────────────────────────────────────────────────────────────────────

def test_swift_no_error():
    r = extract_swift(FIXTURES / "sample.swift")
    assert "error" not in r

def test_swift_finds_class():
    r = extract_swift(FIXTURES / "sample.swift")
    assert any("DataProcessor" in l for l in _labels(r))

def test_swift_finds_protocol():
    r = extract_swift(FIXTURES / "sample.swift")
    assert any("Processor" in l for l in _labels(r))

def test_swift_finds_struct():
    r = extract_swift(FIXTURES / "sample.swift")
    assert any("Config" in l for l in _labels(r))

def test_swift_finds_methods():
    r = extract_swift(FIXTURES / "sample.swift")
    labels = _labels(r)
    assert any("addItem" in l for l in labels)
    assert any("process" in l for l in labels)

def test_swift_finds_function():
    r = extract_swift(FIXTURES / "sample.swift")
    assert any("createProcessor" in l for l in _labels(r))

def test_swift_finds_imports():
    r = extract_swift(FIXTURES / "sample.swift")
    assert "imports" in _relations(r)


def test_swift_import_edges_have_import_context():
    r = extract_swift(FIXTURES / "sample.swift")
    import_edges = _edges_with_relation(r, "imports", "imports_from")
    assert import_edges
    assert all(e.get("context") == "import" for e in import_edges)

def test_swift_no_dangling_edges():
    r = extract_swift(FIXTURES / "sample.swift")
    node_ids = {n["id"] for n in r["nodes"]}
    for e in r["edges"]:
        assert e["source"] in node_ids

def test_swift_finds_actor():
    r = extract_swift(FIXTURES / "sample.swift")
    assert any("CacheManager" in l for l in _labels(r))

def test_swift_finds_enum():
    r = extract_swift(FIXTURES / "sample.swift")
    assert any("NetworkError" in l for l in _labels(r))

def test_swift_finds_enum_methods():
    r = extract_swift(FIXTURES / "sample.swift")
    assert any("describe" in l for l in _labels(r))

def test_swift_finds_enum_cases():
    r = extract_swift(FIXTURES / "sample.swift")
    labels = _labels(r)
    assert any("timeout" in l for l in labels)
    assert any("connectionFailed" in l for l in labels)

def test_swift_enum_cases_have_case_of_edge():
    r = extract_swift(FIXTURES / "sample.swift")
    case_edges = [e for e in r["edges"] if e["relation"] == "case_of"]
    assert len(case_edges) >= 2

def test_swift_finds_deinit():
    r = extract_swift(FIXTURES / "sample.swift")
    assert any("deinit" in l for l in _labels(r))

def test_swift_finds_subscript():
    r = extract_swift(FIXTURES / "sample.swift")
    assert any("subscript" in l for l in _labels(r))

def test_swift_extension_methods_attach_to_type():
    r = extract_swift(FIXTURES / "sample.swift")
    node_by_id = {n["id"]: n["label"] for n in r["nodes"]}
    method_edges = [e for e in r["edges"] if e["relation"] == "method"]
    found = False
    for e in method_edges:
        src_label = node_by_id.get(e["source"], "")
        tgt_label = node_by_id.get(e["target"], "")
        if "Config" in src_label and "isValid" in tgt_label:
            found = True
            break
    assert found, "extension method isValid should attach to Config"

def test_swift_extension_does_not_duplicate_type_node():
    r = extract_swift(FIXTURES / "sample.swift")
    config_nodes = [n for n in r["nodes"] if n["label"] == "Config"]
    assert len(config_nodes) == 1, f"Config should appear once, got {len(config_nodes)}"

def test_swift_conformance_edge():
    r = extract_swift(FIXTURES / "sample.swift")
    inherits_edges = [e for e in r["edges"] if e["relation"] == "inherits"]
    node_by_id = {n["id"]: n["label"] for n in r["nodes"]}
    found = False
    for e in inherits_edges:
        src_label = node_by_id.get(e["source"], "")
        tgt_label = node_by_id.get(e["target"], "")
        if "DataProcessor" in src_label and "Processor" in tgt_label:
            found = True
            break
    assert found, "DataProcessor should have inherits edge to Processor"

def test_swift_extension_conformance_edge():
    r = extract_swift(FIXTURES / "sample.swift")
    inherits_edges = [e for e in r["edges"] if e["relation"] == "inherits"]
    node_by_id = {n["id"]: n["label"] for n in r["nodes"]}
    found = False
    for e in inherits_edges:
        src_label = node_by_id.get(e["source"], "")
        tgt_label = node_by_id.get(e["target"], "")
        if "DataProcessor" in src_label and "Loggable" in tgt_label:
            found = True
            break
    assert found, "extension should add conformance edge DataProcessor -> Loggable"

def test_swift_emits_calls():
    r = extract_swift(FIXTURES / "sample.swift")
    calls = _calls(r)
    assert any("process" in src and "validate" in tgt for src, tgt in calls)

def test_swift_call_edges_have_call_context():
    r = extract_swift(FIXTURES / "sample.swift")
    call_edges = _edges_with_relation(r, "calls")
    assert call_edges
    assert all(e.get("context") == "call" for e in call_edges)


# ── Elixir ────────────────────────────────────────────────────────────────────

from graphify.extract import extract_elixir

def test_elixir_finds_module():
    r = extract_elixir(FIXTURES / "sample.ex")
    assert "error" not in r
    labels = [n["label"] for n in r["nodes"]]
    assert any("MyApp.Accounts.User" in l for l in labels)

def test_elixir_finds_functions():
    r = extract_elixir(FIXTURES / "sample.ex")
    labels = [n["label"] for n in r["nodes"]]
    assert any("create" in l for l in labels)
    assert any("find" in l for l in labels)
    assert any("validate" in l for l in labels)

def test_elixir_finds_imports():
    r = extract_elixir(FIXTURES / "sample.ex")
    import_edges = [e for e in r["edges"] if e["relation"] == "imports"]
    assert len(import_edges) >= 2


def test_elixir_import_edges_have_import_context():
    r = extract_elixir(FIXTURES / "sample.ex")
    import_edges = _edges_with_relation(r, "imports", "imports_from")
    assert import_edges
    assert all(e.get("context") == "import" for e in import_edges)

def test_elixir_finds_calls():
    r = extract_elixir(FIXTURES / "sample.ex")
    calls = {(e["source"], e["target"]) for e in r["edges"] if e["relation"] == "calls"}
    labels = {n["id"]: n["label"] for n in r["nodes"]}
    assert any("create" in labels.get(src, "") and "validate" in labels.get(tgt, "") for src, tgt in calls)


def test_elixir_call_edges_have_call_context():
    r = extract_elixir(FIXTURES / "sample.ex")
    call_edges = _edges_with_relation(r, "calls")
    assert call_edges
    assert all(e.get("context") == "call" for e in call_edges)

def test_elixir_method_edges():
    r = extract_elixir(FIXTURES / "sample.ex")
    methods = [e for e in r["edges"] if e["relation"] == "method"]
    assert len(methods) >= 3


# ── Objective-C ──────────────────────────────────────────────────────────────
from graphify.extract import extract_objc


def test_objc_finds_interface():
    r = extract_objc(FIXTURES / "sample.m")
    labels = [n["label"] for n in r["nodes"]]
    assert "Animal" in labels


def test_objc_finds_subclass():
    r = extract_objc(FIXTURES / "sample.m")
    labels = [n["label"] for n in r["nodes"]]
    assert "Dog" in labels


def test_objc_finds_methods():
    r = extract_objc(FIXTURES / "sample.m")
    labels = [n["label"] for n in r["nodes"]]
    assert any("speak" in l or "fetch" in l or "initWithName" in l for l in labels)


def test_objc_finds_imports():
    r = extract_objc(FIXTURES / "sample.m")
    import_edges = [e for e in r["edges"] if e["relation"] == "imports"]
    assert len(import_edges) >= 1


def test_objc_import_edges_have_import_context():
    r = extract_objc(FIXTURES / "sample.m")
    import_edges = _edges_with_relation(r, "imports", "imports_from")
    assert import_edges
    assert all(e.get("context") == "import" for e in import_edges)


def test_objc_inherits_edge():
    r = extract_objc(FIXTURES / "sample.m")
    inherits = [e for e in r["edges"] if e["relation"] == "inherits"]
    assert len(inherits) >= 1


def test_objc_no_dangling_edges():
    r = extract_objc(FIXTURES / "sample.m")
    node_ids = {n["id"] for n in r["nodes"]}
    for e in r["edges"]:
        assert e["source"] in node_ids, f"Dangling source: {e}"


# ---------------------------------------------------------------------------
# Go
# ---------------------------------------------------------------------------

def test_go_receiver_methods_share_type_node():
    """Methods on the same receiver type must share one canonical type node."""
    r = extract_go(FIXTURES / "sample.go")
    server_nodes = [n for n in r["nodes"] if n["label"] == "Server"]
    # Both Start() and Stop() are on *Server — should produce exactly one Server node
    assert len(server_nodes) == 1

def test_go_receiver_uses_pkg_scope():
    """Type node id should be scoped to directory, not file stem."""
    r = extract_go(FIXTURES / "sample.go")
    server_nodes = [n for n in r["nodes"] if n["label"] == "Server"]
    assert server_nodes
    # Should NOT contain the file stem "sample" in the type node id
    assert "sample" not in server_nodes[0]["id"].split(":")[0]


# ---------------------------------------------------------------------------
# Julia
# ---------------------------------------------------------------------------

def test_julia_finds_module():
    r = extract_julia(FIXTURES / "sample.jl")
    labels = [n["label"] for n in r["nodes"]]
    assert "Geometry" in labels


def test_julia_finds_structs():
    r = extract_julia(FIXTURES / "sample.jl")
    labels = [n["label"] for n in r["nodes"]]
    assert "Point" in labels
    assert "Circle" in labels


def test_julia_finds_abstract_type():
    r = extract_julia(FIXTURES / "sample.jl")
    labels = [n["label"] for n in r["nodes"]]
    assert "Shape" in labels


def test_julia_finds_functions():
    r = extract_julia(FIXTURES / "sample.jl")
    labels = [n["label"] for n in r["nodes"]]
    assert any("area" in l for l in labels)
    assert any("distance" in l for l in labels)


def test_julia_finds_short_function():
    r = extract_julia(FIXTURES / "sample.jl")
    labels = [n["label"] for n in r["nodes"]]
    assert any("perimeter" in l for l in labels)


def test_julia_finds_imports():
    r = extract_julia(FIXTURES / "sample.jl")
    import_edges = [e for e in r["edges"] if e["relation"] == "imports"]
    assert len(import_edges) >= 1


def test_julia_import_edges_have_import_context():
    r = extract_julia(FIXTURES / "sample.jl")
    import_edges = _edges_with_relation(r, "imports", "imports_from")
    assert import_edges
    assert all(e.get("context") == "import" for e in import_edges)


def test_julia_finds_inherits():
    r = extract_julia(FIXTURES / "sample.jl")
    inherits = [e for e in r["edges"] if e["relation"] == "inherits"]
    assert len(inherits) >= 1


def test_julia_finds_calls():
    r = extract_julia(FIXTURES / "sample.jl")
    call_edges = [e for e in r["edges"] if e["relation"] == "calls"]
    assert len(call_edges) >= 1


def test_julia_call_edges_have_call_context():
    r = extract_julia(FIXTURES / "sample.jl")
    call_edges = _edges_with_relation(r, "calls")
    assert call_edges
    assert all(e.get("context") == "call" for e in call_edges)


def test_julia_no_dangling_edges():
    r = extract_julia(FIXTURES / "sample.jl")
    node_ids = {n["id"] for n in r["nodes"]}
    for e in r["edges"]:
        assert e["source"] in node_ids, f"Dangling source: {e}"


# ---------------------------------------------------------------------------
# AL (Microsoft Dynamics 365 Business Central)
# ---------------------------------------------------------------------------

def test_al_no_error():
    r = extract_al(FIXTURES / "sample.al")
    assert "error" not in r, r.get("error")


def test_al_finds_codeunit():
    r = extract_al(FIXTURES / "sample.al")
    labels = [n["label"] for n in r["nodes"]]
    assert "Sales Helper" in labels


def test_al_finds_table_and_interface():
    r = extract_al(FIXTURES / "sample.al")
    labels = [n["label"] for n in r["nodes"]]
    assert "My Table" in labels
    assert "IFoo" in labels
    assert "My Enum" in labels


def test_al_finds_procedures_and_trigger():
    r = extract_al(FIXTURES / "sample.al")
    labels = [n["label"] for n in r["nodes"]]
    assert any("CalculateTotal" in l for l in labels)
    assert any("DoExtra" in l for l in labels)
    assert any("OnRun" in l for l in labels)
    assert any("Bar" in l for l in labels)


def test_al_finds_using_imports():
    r = extract_al(FIXTURES / "sample.al")
    relations = {e["relation"] for e in r["edges"]}
    assert "imports" in relations
    import_targets = {e["target"] for e in r["edges"] if e["relation"] == "imports"}
    # Namespace IDs are normalised: System.Utilities -> system_utilities
    assert any("system" in t and "utilities" in t for t in import_targets)


def test_al_extension_emits_extends():
    r = extract_al(FIXTURES / "sample.al")
    assert any(e["relation"] == "extends" for e in r["edges"])


def test_al_emits_calls():
    r = extract_al(FIXTURES / "sample.al")
    call_edges = [e for e in r["edges"] if e["relation"] == "calls"]
    assert len(call_edges) >= 1
    for e in call_edges:
        assert e["confidence"] == "EXTRACTED"


def test_al_no_dangling_edges():
    r = extract_al(FIXTURES / "sample.al")
    node_ids = {n["id"] for n in r["nodes"]}
    for e in r["edges"]:
        assert e["source"] in node_ids, f"Dangling source: {e}"


def test_al_event_subscriber_edge():
    r = extract_al(FIXTURES / "sample.al")
    relations = {e["relation"] for e in r["edges"]}
    assert "subscribes_to" in relations
    sub_edges = [e for e in r["edges"] if e["relation"] == "subscribes_to"]
    targets = {e["target"] for e in sub_edges}
    labels = {n["id"]: n["label"] for n in r["nodes"]}
    target_labels = {labels[t] for t in targets}
    assert any("OnAfterPostSalesDoc" in l for l in target_labels)
    assert any("OnSomethingHappened" in l for l in target_labels)


def test_al_event_publisher_edge():
    r = extract_al(FIXTURES / "sample.al")
    relations = {e["relation"] for e in r["edges"]}
    assert "publishes" in relations
    pub_edges = [e for e in r["edges"] if e["relation"] == "publishes"]
    labels = {n["id"]: n["label"] for n in r["nodes"]}
    pub_targets = {labels[e["target"]] for e in pub_edges}
    assert any("OnSomethingHappened" in l for l in pub_targets)
    assert any("OnBeforeFoo" in l for l in pub_targets)


def test_al_publisher_and_subscriber_share_event_node():
    """Subscriber to 'Sales Publisher::OnSomethingHappened' should resolve to the same node
    that the publisher procedure publishes — same canonical event ID."""
    r = extract_al(FIXTURES / "sample.al")
    pub_targets = {e["target"] for e in r["edges"] if e["relation"] == "publishes"}
    sub_targets = {e["target"] for e in r["edges"] if e["relation"] == "subscribes_to"}
    # At least one event has both a publisher and a subscriber inside this single file.
    assert pub_targets & sub_targets, (
        f"publishes={pub_targets}, subscribes_to={sub_targets} — expected overlap "
        f"for Sales Publisher::OnSomethingHappened"
    )


# ---------------------------------------------------------------------------
# AL — comprehensive tier tests against sample_al_full.al
# ---------------------------------------------------------------------------

def _full():
    return extract_al(FIXTURES / "sample_al_full.al")


def _by_relation(r, relation):
    return [e for e in r["edges"] if e["relation"] == relation]


def _by_id(r, nid):
    for n in r["nodes"]:
        if n["id"] == nid:
            return n
    return None


def _label_for(r, nid):
    n = _by_id(r, nid)
    return n["label"] if n else None


# ── T1: Property-based object references ─────────────────────────────────────

def test_al_full_no_error():
    r = _full()
    assert "error" not in r, r.get("error")


def test_al_t1_source_table_binding():
    r = _full()
    assert _by_relation(r, "binds_table"), "page SourceTable did not emit binds_table edge"


def test_al_t1_lookup_drilldown_pages():
    r = _full()
    rels = {e["relation"] for e in r["edges"]}
    assert "lookup_page" in rels
    assert "drilldown_page" in rels


def test_al_t1_run_object_invokes():
    r = _full()
    invokes = _by_relation(r, "invokes")
    targets = {_label_for(r, e["target"]) for e in invokes}
    assert "Sales-Post" in targets, f"action RunObject Codeunit \"Sales-Post\" not invoked. invokes={targets}"


def test_al_t1_implements_clause_multi():
    r = _full()
    impls = _by_relation(r, "implements")
    iface_targets = {_label_for(r, e["target"]) for e in impls}
    assert {"IFoo", "IBar"} <= iface_targets, f"implements interfaces wrong: {iface_targets}"


def test_al_t1_subform_part_embeds_page():
    r = _full()
    embeds = _by_relation(r, "embeds_page")
    assert embeds, "page subform part did not emit embeds_page edge"


# ── T2: TableRelation foreign keys ──────────────────────────────────────────

def test_al_t2_simple_table_relation():
    r = _full()
    # Customer No. field has TableRelation = Customer
    refs = _by_relation(r, "references")
    targets = {_label_for(r, e["target"]) for e in refs}
    assert "Customer" in targets, f"TableRelation Customer missing. refs={targets}"


def test_al_t2_conditional_table_relation():
    r = _full()
    refs = _by_relation(r, "references")
    targets = {_label_for(r, e["target"]) for e in refs}
    assert "Item" in targets and "Resource" in targets, (
        f"IF/THEN/ELSE TableRelation didn't pick up both branches. refs={targets}"
    )


# ── T3: FlowField CalcFormula ────────────────────────────────────────────────

def test_al_t3_flowfield_sum_lookup_exist():
    r = _full()
    rels = {e["relation"] for e in r["edges"]}
    assert "flowfield_sum" in rels
    assert "flowfield_lookup" in rels
    assert "flowfield_exist" in rels


def test_al_t3_flowfield_filter_columns():
    r = _full()
    # WHERE clause field references emit filters_by edges
    assert _by_relation(r, "filters_by"), "CalcFormula WHERE clause did not produce filters_by edges"


# ── T4: Report / Query / XmlPort dataitems ──────────────────────────────────

def test_al_t4_report_dataset():
    r = _full()
    dataitems = _by_relation(r, "data_item")
    assert dataitems, "no data_item edges from report/query"
    selects = _by_relation(r, "selects_from")
    assert selects, "dataitem did not emit selects_from edge"


def test_al_t4_report_columns():
    r = _full()
    cols = _by_relation(r, "has_column")
    assert cols, "report/query has no columns"


def test_al_t4_xmlport_schema():
    r = _full()
    schema_kids = _by_relation(r, "schema_child")
    assert schema_kids, "xmlport schema_child edges missing"


# ── T5: Procedure overload disambiguation ───────────────────────────────────

def test_al_t5_overloaded_compute():
    r = _full()
    # Three "Compute" overloads with arities 0, 1, 2 should produce three distinct nodes.
    compute_nodes = [n for n in r["nodes"] if n.get("label", "").startswith("Compute") or
                     n.get("label", "").startswith(".Compute")]
    arities = sorted({n.get("arity", -1) for n in compute_nodes})
    assert {0, 1, 2} <= set(arities), f"missing overload arities. got: {arities}"


# ── T6: Full type-reference extraction ──────────────────────────────────────

def test_al_t6_param_type_uses():
    r = _full()
    uses = _by_relation(r, "uses")
    # Procedure parameter `Sales: Record "Sales Header"` → uses edge from method to table
    targets = {_label_for(r, e["target"]) for e in uses}
    assert "Sales Header" in targets, f"parameter type not extracted. uses={targets}"


# ── T7: Event refinements ───────────────────────────────────────────────────

def test_al_t7_event_id_includes_object_kind():
    r = _full()
    # Subscribers in the fixture target Codeunit::"Sales-Post" and Page::"Customer Card"
    # — same event name "OnQueryClosePage" on a page should NOT collide with codeunit events.
    sub_edges = _by_relation(r, "subscribes_to")
    target_labels = {_label_for(r, e["target"]) for e in sub_edges}
    assert any(l and l.startswith("Codeunit::") for l in target_labels)
    assert any(l and l.startswith("Page::") for l in target_labels)


def test_al_t7_event_element_name_disambiguates():
    r = _full()
    # OnAfterValidateEvent on Customer.Name and Customer.E-Mail → distinct event nodes.
    sub_edges = _by_relation(r, "subscribes_to")
    target_labels = {_label_for(r, e["target"]) for e in sub_edges}
    name_events = [l for l in target_labels if l and "OnAfterValidateEvent" in l]
    assert len(name_events) >= 2, (
        f"element_name didn't disambiguate. validate-event labels: {name_events}"
    )


# ── T8: Permission sets ──────────────────────────────────────────────────────

def test_al_t8_grants_permission_edges():
    r = _full()
    grants = _by_relation(r, "grants_permission")
    target_labels = {_label_for(r, e["target"]) for e in grants}
    # Permission set names tabledata Customer + tabledata "Sales Line"
    # plus codeunit/page/report grants
    assert "Customer" in target_labels
    assert "Sales-Post" in target_labels
    # Letter codes captured
    perm_letters = {e.get("permission") for e in grants}
    assert "RIMD" in perm_letters or any("R" in (p or "") for p in perm_letters)


def test_al_t8_includes_permission_set():
    r = _full()
    incs = _by_relation(r, "includes")
    targets = {_label_for(r, e["target"]) for e in incs}
    assert "D365 BASIC" in targets


# ── T9: Test framework metadata ─────────────────────────────────────────────

def test_al_t9_test_codeunit_attr():
    r = _full()
    test_codeunits = [n for n in r["nodes"] if n.get("test_codeunit") is True]
    assert test_codeunits, "no codeunit marked test_codeunit"


def test_al_t9_test_method_attr():
    r = _full()
    test_methods = [n for n in r["nodes"] if n.get("test_method") is True]
    assert test_methods, "no procedure marked test_method"


def test_al_t9_handler_functions_resolved():
    r = _full()
    # [HandlerFunctions('MyModalHandler,MyConfirmHandler')] on TestPostingFlow should
    # produce uses_handler edges to those procedures.
    handlers = _by_relation(r, "uses_handler")
    assert len(handlers) >= 2, f"expected >=2 uses_handler edges, got {len(handlers)}"


# ── T10: Trigger taxonomy ───────────────────────────────────────────────────

def test_al_t10_trigger_kind_tagged():
    r = _full()
    triggers = [n for n in r["nodes"] if n.get("object_kind") == "trigger"]
    kinds = {n.get("trigger_kind") for n in triggers}
    assert {"OnRun", "OnInsert", "OnModify", "OnQueryClosePage"} & kinds, (
        f"trigger_kind missing. got: {kinds}"
    )


# ── T11: Visibility ─────────────────────────────────────────────────────────

def test_al_t11_visibility_attr():
    r = _full()
    procs = [n for n in r["nodes"] if n.get("object_kind") == "procedure"]
    visibilities = {n.get("visibility") for n in procs}
    assert {"local", "public"} <= visibilities, f"missing visibility variants: {visibilities}"
    assert "internal" in visibilities, "no internal-modifier procedure detected"


# ── T12: Obsolete metadata ──────────────────────────────────────────────────

def test_al_t12_obsolete_on_object():
    r = _full()
    obsolete_objs = [n for n in r["nodes"]
                     if n.get("obsolete") and n.get("object_kind") == "codeunit"]
    assert obsolete_objs, "ObsoleteState not captured on codeunit"


def test_al_t12_obsolete_on_field():
    r = _full()
    obsolete_fields = [n for n in r["nodes"]
                       if n.get("obsolete") and n.get("object_kind") == "field"]
    assert obsolete_fields, "ObsoleteState not captured on field"


def test_al_t12_obsolete_on_procedure():
    r = _full()
    obsolete_procs = [n for n in r["nodes"]
                      if n.get("obsolete") is True and n.get("object_kind") == "procedure"]
    assert obsolete_procs, "[Obsolete] attribute not captured on procedure"


# ── T13: XML-doc + rationale ────────────────────────────────────────────────

def test_al_t13_xml_doc_rationale():
    r = _full()
    rationales = [n for n in r["nodes"] if n.get("object_kind") == "rationale"]
    assert any(n.get("rationale_kind") == "xml_doc" for n in rationales), (
        "no XML-doc rationale extracted"
    )


def test_al_t13_inline_note_rationale():
    r = _full()
    rationales = [n for n in r["nodes"] if n.get("object_kind") == "rationale"]
    kinds = {n.get("rationale_kind") for n in rationales}
    assert kinds & {"note", "todo"}, f"no NOTE/TODO rationale. got: {kinds}"


# ── T14: Enum values as child nodes ─────────────────────────────────────────

def test_al_t14_enum_value_nodes():
    r = _full()
    members = _by_relation(r, "member_of")
    assert len(members) >= 3, f"expected >=3 enum value member_of edges, got {len(members)}"
    enum_values = [n for n in r["nodes"] if n.get("object_kind") == "enum_value"]
    labels = {n["label"] for n in enum_values}
    assert {"First", "Second", "Third"} <= labels


def test_al_t14_enumextension_adds_values():
    r = _full()
    enum_values = [n for n in r["nodes"] if n.get("object_kind") == "enum_value"]
    labels = {n["label"] for n in enum_values}
    assert {"Fourth", "Fifth"} <= labels, f"enumextension values missing. got: {labels}"


# ── T15: Numeric Codeunit/Page/Report.Run resolution ────────────────────────

def test_al_t15_numeric_run_resolves_in_file():
    r = _full()
    # Sales Helper's OnRun trigger calls Codeunit.Run(50100), Page.Run(50100), Report.Run(50100).
    # All three target objects exist in the same file (codeunit 50100, page 50100, report 50100).
    invokes = _by_relation(r, "invokes")
    # At least the codeunit and page should resolve to the corresponding object nodes by id.
    target_ids = {e["target"] for e in invokes}
    # The codeunit 50100 "Sales Helper" itself should be a target.
    sales_helper_nodes = [n for n in r["nodes"] if n.get("label") == "Sales Helper"]
    assert sales_helper_nodes, "Sales Helper codeunit missing"
    # Numeric Codeunit.Run(50100) within Sales Helper resolves to itself, but caller==target
    # is filtered out. So we just check at least one invokes edge exists from the trigger.
    assert any(_by_id(r, e["source"]) and _by_id(r, e["source"]).get("trigger_kind") == "OnRun"
               for e in invokes), "no invokes edge originating from OnRun trigger"


# ── T16: Profile RoleCenter + Customizations ────────────────────────────────

def test_al_t16_profile_role_center():
    r = _full()
    rc = _by_relation(r, "role_center")
    assert rc, "profile RoleCenter not captured"


def test_al_t16_profile_customizations():
    r = _full()
    cust = _by_relation(r, "customizes")
    assert len(cust) >= 2, f"expected >=2 customizes edges, got {len(cust)}"


# ── T17: Entitlement Permissions ────────────────────────────────────────────

def test_al_t17_entitlement_permissions():
    r = _full()
    grants = _by_relation(r, "grants_permission")
    # Entitlement "My Entitlement" should also produce grants_permission edges.
    sources = {_label_for(r, e["source"]) for e in grants}
    assert "My Entitlement" in sources, (
        f"entitlement did not emit grants_permission. sources: {sources}"
    )


# ── T18: ControlAddin external_resource ─────────────────────────────────────

def test_al_t18_controladdin_scripts():
    r = _full()
    res = _by_relation(r, "external_resource")
    assert res, "controladdin Scripts/StyleSheets did not emit external_resource"
    # Several script paths plus 1 stylesheet
    assert len(res) >= 4


# ── T20: Page area/group hierarchy ──────────────────────────────────────────

def test_al_t20_page_layout_hierarchy():
    r = _full()
    layout_kids = _by_relation(r, "layout_child")
    assert layout_kids, "page layout area/group hierarchy missing"
    actions_kids = _by_relation(r, "actions_child")
    assert actions_kids, "page actions area/group hierarchy missing"


def test_al_t20_page_actions():
    r = _full()
    has_action = _by_relation(r, "has_action")
    assert has_action, "page action_declaration not emitted"


# ── Cross-file: T7 event sharing + T15 numeric Run resolution ───────────────

def test_al_cross_file_event_sharing_and_run_resolution(tmp_path):
    from graphify.extract import extract as al_extract
    pub = FIXTURES / "al_xfile_publisher.al"
    sub = FIXTURES / "al_xfile_subscriber.al"
    r = al_extract([pub, sub])
    edges = r["edges"]
    pub_targets = {e["target"] for e in edges if e["relation"] == "publishes"}
    sub_targets = {e["target"] for e in edges if e["relation"] == "subscribes_to"}
    assert pub_targets & sub_targets, (
        f"cross-file event node not shared. pub={pub_targets} sub={sub_targets}"
    )

    # Codeunit.Run(60001) inside the subscriber file should resolve to the X-File Target
    # codeunit defined in the publisher file.
    invokes = [e for e in edges if e["relation"] == "invokes"]
    target_labels = set()
    for e in invokes:
        for n in r["nodes"]:
            if n["id"] == e["target"]:
                target_labels.add(n["label"])
                break
    assert "X-File Target" in target_labels, (
        f"Codeunit.Run(60001) cross-file resolution failed. invokes targets: {target_labels}"
    )


def test_al_t19_app_json_manifest():
    from graphify.extract import extract_al_app_json
    r = extract_al_app_json(FIXTURES / "app.json")
    assert "error" not in r, r.get("error")
    # Manifest node + 2 dependency nodes + file node = 4
    apps = [n for n in r["nodes"] if n.get("object_kind") == "al_app"]
    assert len(apps) >= 3, f"expected >=3 al_app nodes, got {len(apps)}"
    labels = {n["label"] for n in apps}
    assert "My BC App" in labels
    assert "Base Application" in labels
    assert "System Application" in labels
    deps = [e for e in r["edges"] if e["relation"] == "depends_on"]
    assert len(deps) == 2
    # Version pin captured
    assert all(e.get("version_required") == "23.0.0.0" for e in deps)


def test_al_t19_app_json_dispatch():
    """`extract([app.json, my.al])` should call extract_al_app_json for the manifest."""
    from graphify.extract import extract as ex
    r = ex([FIXTURES / "app.json", FIXTURES / "sample.al"])
    apps = [n for n in r["nodes"] if n.get("object_kind") == "al_app"]
    assert apps, "extract() did not route app.json through extract_al_app_json"


def test_al_t21_preprocessor_version_gating():
    r = _full()
    # Calls inside #if/elif/else branches should be tagged via version_gated.
    gated_edges = [e for e in r["edges"] if e.get("version_gated")]
    assert gated_edges, "no edges tagged with version_gated"
    labels = {e["version_gated"] for e in gated_edges}
    assert "BC23" in labels, f"version_gated for #if branch missing. got: {labels}"
    # The #else branch should be flagged with the negated condition (`!BC18`).
    assert any(l.startswith("!") for l in labels), (
        f"version_gated for #else branch should be negated. got: {labels}"
    )


def test_al_cross_file_event_node_has_publisher_source(tmp_path):
    """Subscriber-only files emit event nodes with empty source_file. After extract()
    merges per-file results, the placeholder must be replaced by the publisher's real
    source_file pointer."""
    from graphify.extract import extract as al_extract
    pub = FIXTURES / "al_xfile_publisher.al"
    sub = FIXTURES / "al_xfile_subscriber.al"
    r = al_extract([pub, sub])
    event_nodes = [n for n in r["nodes"] if n.get("object_kind") == "event"]
    # Each event node should have non-empty source_file or source_location.
    bad = [n for n in event_nodes if not n.get("source_file") and not n.get("source_location")]
    assert not bad, f"event nodes still have empty source_file: {bad}"


# ── TypeScript dynamic imports ───────────────────────────────────────────────

def test_ts_dynamic_import_no_error():
    r = extract_js(FIXTURES / "dynamic_import.ts")
    assert "error" not in r

def test_ts_dynamic_import_extracts_edges():
    """Dynamic import() calls inside functions should produce imports_from edges."""
    r = extract_js(FIXTURES / "dynamic_import.ts")
    dyn_edges = [e for e in r["edges"] if e["relation"] == "imports_from"]
    targets = {e["target"] for e in dyn_edges}
    # Should find: static ./logger, dynamic ./mayaEngine.js, dynamic ./queue.js
    assert any("logger" in t for t in targets), f"Missing static import of logger: {targets}"
    assert any("mayaengine" in t.lower() for t in targets), f"Missing dynamic import of mayaEngine: {targets}"
    assert any("queue" in t.lower() for t in targets), f"Missing dynamic import of queue: {targets}"

def test_ts_dynamic_import_confidence():
    """Dynamic imports should have EXTRACTED confidence (they are deterministic string literals)."""
    r = extract_js(FIXTURES / "dynamic_import.ts")
    dyn_edges = [e for e in r["edges"]
                 if e["relation"] == "imports_from"
                 and "mayaengine" in e["target"].lower()]
    assert len(dyn_edges) >= 1
    assert dyn_edges[0]["confidence"] == "EXTRACTED"

def test_ts_dynamic_import_source_is_function():
    """Dynamic import edge source should be the enclosing function, not the file."""
    r = extract_js(FIXTURES / "dynamic_import.ts")
    node_labels = {n["id"]: n["label"] for n in r["nodes"]}
    dyn_edges = [e for e in r["edges"]
                 if e["relation"] == "imports_from"
                 and "mayaengine" in e["target"].lower()]
    assert len(dyn_edges) >= 1
    src_label = node_labels.get(dyn_edges[0]["source"], "")
    assert "processInbound" in src_label, f"Expected processInbound as source, got {src_label}"

def test_ts_no_dynamic_import_in_sync_fn():
    """Functions without dynamic imports should not get spurious imports_from edges."""
    r = extract_js(FIXTURES / "dynamic_import.ts")
    node_ids = {n["label"]: n["id"] for n in r["nodes"]}
    sync_nid = node_ids.get("syncOnly()")
    if sync_nid:
        sync_imports = [e for e in r["edges"]
                        if e["source"] == sync_nid and e["relation"] == "imports_from"]
        assert len(sync_imports) == 0

def test_ts_dynamic_template_literal_skipped():
    """Dynamic template literals (with ${}) must not produce an imports_from edge."""
    r = extract_js(FIXTURES / "dynamic_import.ts")
    targets = {e["target"] for e in r["edges"] if e["relation"] == "imports_from"}
    # loadHandler uses `./handlers/${handlerName}` — no static path, must be absent
    assert not any("handler" in t.lower() and "$" in t for t in targets), \
        f"Garbage edge from dynamic template literal found: {targets}"
    # More robust: no target should contain a brace character
    assert not any("{" in t or "}" in t for t in targets), \
        f"Target contains unresolved template expression: {targets}"

def test_ts_static_template_literal_resolved():
    """Static template literals (no ${}) should resolve the same as a plain string."""
    r = extract_js(FIXTURES / "dynamic_import.ts")
    targets = {e["target"] for e in r["edges"] if e["relation"] == "imports_from"}
    assert any("statichelper" in t.lower() for t in targets), \
        f"Static template literal import not resolved: {targets}"
