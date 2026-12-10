# Messages of the shell scripts.
#
# Texts are in lang/<code>.sh; lang/en.sh is loaded first, so a missing text
# falls back to English. The language comes from HP200_LANG, otherwise from
# LC_ALL / LC_MESSAGES / LANG (de_DE.UTF-8 -> de). A new language only needs a
# new file lang/<code>.sh with the keys of lang/en.sh.

_hp200_lang_dir=$(dirname -- "${BASH_SOURCE[0]}")/lang

HP200_LANG=${HP200_LANG:-${LC_ALL:-${LC_MESSAGES:-${LANG:-en}}}}
HP200_LANG=${HP200_LANG%%[_.@]*}
if [[ ! $HP200_LANG =~ ^[a-z]{2,3}$ || ! -f $_hp200_lang_dir/$HP200_LANG.sh ]]; then
 HP200_LANG=en
fi

declare -A T=()
. "$_hp200_lang_dir/en.sh"
[[ $HP200_LANG == en ]] || . "$_hp200_lang_dir/$HP200_LANG.sh"

# msg KEY [ARG...]: print the text of KEY; the text is a printf format.
msg() {
 local format=${T[$1]-$1}
 shift
 # shellcheck disable=SC2059
 printf -- "$format\n" "$@"
}
