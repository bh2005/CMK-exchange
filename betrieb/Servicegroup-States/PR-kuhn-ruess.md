servicegroup_states 1.1.0: group size without uncounted members, no self-counting, unreachable sites, TLS

## Summary

Some fixes for `servicegroup_states`. Found these while testing 1.0.0 for groups of workstations which are switched off now and then.

- **The group size includes members which are not counted.** "All members" and "percent" compared the affected members against `num_services`. Members in a downtime or acknowledged ones are left out of the count but stayed in the size:

  | Scenario | 1.0.0 | 1.1.0 |
  | --- | --- | --- |
  | Mode *all*, 3 members: 1 in a downtime and OK, 2 CRIT | OK | CRIT |
  | Mode *50 %*, 10 members: 6 in a downtime, 3 of the other 4 CRIT | OK | CRIT |

  The services query now also returns OK members in a downtime, members on a host which is not UP, and the plug-in's own services. The check leaves every member it does not count out of the group size. This costs a few extra rows: only members of hosts in a downtime or not UP, healthy members are still not transferred.

- **A `Service Group` service could count itself.** If a service group rule makes the service a member of the group it monitors, its last CRIT counts as a CRIT member and keeps the service CRIT. Services with `check_command = check_mk-servicegroup_states` are never counted now.

- **An unreachable site went unnoticed.** With several sockets, a failing site only went to stderr, and the agent still exited 0. The groups were evaluated on partial counts. The agent now adds a `{"site_errors": [...]}` line. The service goes WARN (new parameter `site_error`). A group that is missing for that reason goes UNKNOWN and names the site, instead of showing a bare "item not found".

- **TLS sockets.** New socket form `tls:<host>:<port>` for sites with encrypted Livestatus. The chain is verified against `$OMD_ROOT/var/ssl/ca-certificates.crt`, the hostname is not, since the site certificate is issued to the site name. `shutdown(SHUT_WR)` is skipped on TLS sockets because `SSLSocket.shutdown()` drops the TLS layer.

- **New option `ignore_host_down`** (default off): don't count members whose host is DOWN or UNREACHABLE. Their services become stale while the host is off, so one switched-off PC in a group of 40 made the group WARN.

- New metric `servicegroup_services_ignored`. The summary shows "n not counted", and the details give the reasons.

## Compatibility

- Defaults are unchanged. Existing rules keep working, and the two new parameters are optional.
- The section stays `servicegroup_states`. The parser returns `{"groups": ..., "site_errors": [...]}` now. A 1.0.0 agent output still parses: its lines have no `site_errors`.
- `version.min_required` stays 2.4.0. Nothing 2.5-specific is used.
- README, checkman and info are updated. `servicegroup_states-1.1.0.mkp` is added next to 1.0.0. Feel free to rebuild it with your own tooling.

## Testing

- Check function run against the real `cmk.agent_based.v2` (2.5.0): the scenarios above, plus own service only, own service plus a real CRIT, all members in a downtime, a site error with the group present, a site error with the group missing, and an empty section.
- Agent run against a fake Livestatus:
  - over a unix socket and a `tls:` socket with a self-signed certificate in `var/ssl/ca-certificates.crt`: the data comes back.
  - with the same certificate missing from the CA file: the TLS connection is refused.
  - with one socket refusing connections: the `site_errors` line is written.
- The rulesets and graphing modules load against the real `cmk.rulesets.v1` and `cmk.graphing.v1`. `Color.GRAY` exists.
- Tested on a live site (2.5.0p18, CMC) with 22 service groups of 2 to 1773 members. Agent and check function were run read-only against the local Livestatus, the plug-in was not installed:
  - Counted members, members in a problem state and stale members of 1.1.0 match independent Livestatus queries for all 22 groups (default parameters).
  - A real case of the first bug: a group with 1773 members, 176 of them CRIT, mode *at least 10 %*. 1.0.0 is OK (176 of 1773 = 9.9 %), 1.1.0 is CRIT (117 members in a downtime are not counted, 176 of 1656 = 10.6 %).
  - Narrow patterns return the matching groups only.
  - With one socket which does not exist, 1.1.0 goes WARN (group present) or UNKNOWN (group missing) and names the socket.
  - A 1.0.0 agent output is processed by the 1.1.0 check.
  - 0.16 s run time, section size 160 KB (1.0.0: 137 KB).
- Not tested on the live site: `tls:` sockets (Livestatus over TCP is disabled there), the self-counting case (needs an installed plug-in; only the `check_mk-<plugin>` format of `check_command` was confirmed). `ignore_host_down` did not change the state of any group with the current data.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
