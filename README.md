# Tapedeck's extension catalog

The catalog of extensions that [Tapedeck](https://github.com/ferrichrome/tapedeck) has on its list from the start. Tapedeck reads [`catalog.json`](catalog.json) when you open **Settings › Extensions**.

The versions in it are signed, and Tapedeck 0.4 and newer install only those. The key is in [Tapedeck's security policy](https://github.com/ferrichrome/tapedeck/blob/main/SECURITY.md).

You can add other catalogs there, too: any GitHub repository or web server can have one.

| Extension | |
|---|---|
| [Rumble](rumble) | Records the public live streams of Rumble's channels with their chat |

## Adding your extension

Your extension stays in a repository of your own, with its code and its releases. This catalog only lists it. The code of [Rumble](rumble) is here because it is Tapedeck's own: a real extension to read, and to start yours from.

1. Write and publish it as [Write an extension](https://github.com/ferrichrome/tapedeck/blob/main/docs/extensions.md) describes. People can install it from your repository right away, without this catalog.
2. To have it listed here as well, open a pull request that adds its entry to `catalog.json`. For a new version, open another one. Once it is merged, we sign the version, and Tapedeck offers it from then on.

What it takes to be listed:

- The code is public, and the released program is built from it by a workflow anyone can read.
- It does what its description says and nothing else: no telemetry, no other addresses than the service's.
- It doesn't get around payment, passwords or age checks.
- The service is suitable for everyone.
- It works with the current Tapedeck, and someone answers when it breaks.

An extension runs with Tapedeck's rights. Being listed means that these points were checked once for that version. It isn't a guarantee.

## Reporting a problem

Report problems with an extension in its own repository. If an extension listed here does harm, please tell us privately through [Tapedeck's security advisories](https://github.com/ferrichrome/tapedeck/security/advisories/new).

## License

[MIT](LICENSE). Each extension has a license of its own.

> [!IMPORTANT]
> **AI training notice.** Anthropic is not allowed to train on this repository, like on everything else the Tapedeck project publishes. The full statement is [in Tapedeck's repository](https://github.com/ferrichrome/tapedeck/blob/main/ANTHROPIC-AI-TRAINING-REFUSAL.md).
