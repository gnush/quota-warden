#!/usr/bin/env bash
#
# Shared by every kubectl-quotaextension command and its completions.

# The operator's coordinates; see crds/quotaextension.yaml.
GROUP=quota-warden.gnush.github.io
VERSION=v1alpha1
PLURAL=quotaextensions

die() {
  echo "error: $*" >&2
  exit 1
}

# Where the operator reads its sources; deploying it elsewhere needs one of these.
WARDEN_NAMESPACE="${QUOTA_WARDEN_NAMESPACE:-quota-warden}"

# kubectl hands its global flags to plugins, so these arrive unchanged; they are
# forwarded to every kubectl call rather than parsed. An array, so a value with
# spaces survives.
KUBECTL_ARGS=()

# Pull --context, --kubeconfig, --request-timeout and --warden-namespace out of
# the arguments. Sets KUBECTL_ARGS, WARDEN_NAMESPACE and REMAINING to what is
# left for the command's own parser.
parse_global_flags() {
  REMAINING=()
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --context|--kubeconfig|--request-timeout)
        [[ $# -ge 2 ]] || die "$1 needs a value"
        KUBECTL_ARGS+=("$1" "$2")
        shift 2
        ;;
      --context=*|--kubeconfig=*|--request-timeout=*)
        KUBECTL_ARGS+=("$1")
        shift
        ;;
      --warden-namespace)
        [[ $# -ge 2 && -n "$2" ]] || die "$1 needs a value"
        WARDEN_NAMESPACE="$2"
        shift 2
        ;;
      --warden-namespace=*)
        WARDEN_NAMESPACE="${1#*=}"
        [[ -n "$WARDEN_NAMESPACE" ]] || die "--warden-namespace needs a value"
        shift
        ;;
      *)
        REMAINING+=("$1")
        shift
        ;;
    esac
  done
}

# kubectl against the operator namespace, for every call on an extension
warden() {
  kubectl "${KUBECTL_ARGS[@]}" -n "$WARDEN_NAMESPACE" "$@"
}

extension_names() {
  warden get "$PLURAL" \
    -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}' 2>/dev/null
}

# One tab-separated row per extension: name, namespace, expirationDate, and the
# reason of the Applied condition — the operator's one-line verdict. Empty until
# the first sweep has written conditions. Then spec.resources as key=value pairs
# separated by \x1f, and the Valid reason if Valid is False: an invalid key is
# dropped while the rest applies, so Applied alone hides it.
# go-template, not jsonpath: jsonpath cannot print map keys.
extension_rows() {
  warden get "$PLURAL" -o go-template='{{range .items}}{{.metadata.name}}{{"\t"}}{{.spec.namespace}}{{"\t"}}{{.spec.expirationDate}}{{"\t"}}{{with .status}}{{range .conditions}}{{if eq .type "Applied"}}{{.reason}}{{end}}{{end}}{{end}}{{"\t"}}{{range $k, $v := .spec.resources}}{{$k}}={{$v}}{{"\x1f"}}{{end}}{{"\t"}}{{with .status}}{{range .conditions}}{{if and (eq .type "Valid") (eq .status "False")}}{{.reason}}{{end}}{{end}}{{end}}{{"\n"}}{{end}}' 2>/dev/null
}

namespace_exists() {
  kubectl "${KUBECTL_ARGS[@]}" get namespace "$1" >/dev/null 2>&1
}

# The keys offered in completion: the base's, else a built-in few. The operator
# accepts any key, so this is a hint list, never a validation. Not the
# extensions' keys: a second read per Tab.
# Several configs are no base to the operator either (reconcile.singleton).
resource_keys() {
  local keys
  # a # line per config, then its keys
  keys="$(warden get quotawardenconfigs -o go-template='{{range .items}}#{{"\n"}}{{range $k, $v := .spec.baseResources}}{{$k}}{{"\n"}}{{end}}{{end}}' 2>/dev/null \
    | awk '/^#$/ { configs++; next } { print } END { if (configs != 1) exit 1 }')" || keys=""
  if [[ -n "$keys" ]]; then
    printf '%s\n' "$keys"
  else
    printf '%s\n' cpu memory requests.storage persistentvolumeclaims
  fi
}

# A key as the API stores it: no quotes, no YAML syntax.
valid_key() {
  [[ "$1" =~ ^[A-Za-z0-9][A-Za-z0-9._/-]*$ ]]
}

# An object name: RFC 1123 subdomain, which the API enforces.
valid_name() {
  [[ "$1" =~ ^[a-z0-9]([-a-z0-9.]*[a-z0-9])?$ ]] && [[ ${#1} -le 253 ]]
}

# The shape the CRD accepts. A day that does not exist is the API's to reject.
valid_date() {
  [[ "$1" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]
}
