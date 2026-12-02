#!/bin/bash
set -euo pipefail

CHAIN="MC_HOST_IN"

add_rule() {
    local fw="$1"
    shift

    "$fw" -w -C "$CHAIN" "$@" 2>/dev/null ||
    "$fw" -w -A "$CHAIN" "$@"
}

for fw in /usr/sbin/iptables /usr/sbin/ip6tables
do
    if ! "$fw" -w -L "$CHAIN" -n >/dev/null 2>&1
    then
        "$fw" -w -N "$CHAIN"
    fi

    # Autoriser les reponses aux connexions existantes
    add_rule "$fw" -m conntrack \
        --ctstate ESTABLISHED,RELATED -j ACCEPT

    if [[ "$fw" == "/usr/sbin/iptables" ]]
    then
        # DHCP
        add_rule "$fw" -p udp \
            --sport 68 --dport 67 -j ACCEPT

        # DNS du MiniCloud
        add_rule "$fw" -d 172.28.50.1 \
            -p udp --dport 53 -j ACCEPT

        add_rule "$fw" -d 172.28.50.1 \
            -p tcp --dport 53 -j ACCEPT

        # Ping vers le bridge
        add_rule "$fw" -d 172.28.50.1 \
            -p icmp --icmp-type echo-request -j ACCEPT
    else
        # ICMPv6 et decouverte des voisins
        add_rule "$fw" -p ipv6-icmp -j ACCEPT
    fi

    # Refuser toutes les autres connexions
    add_rule "$fw" -p tcp \
        -j REJECT --reject-with tcp-reset

    add_rule "$fw" -j DROP

    # Appliquer uniquement au reseau MiniCloud
    if ! "$fw" -w -C INPUT -i virbr-mc \
        -j "$CHAIN" 2>/dev/null
    then
        "$fw" -w -I INPUT 1 \
            -i virbr-mc -j "$CHAIN"
    fi
done

echo "Pare-feu MiniCloud applique."
