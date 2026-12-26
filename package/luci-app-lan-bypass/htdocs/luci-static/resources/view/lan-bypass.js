'use strict';
'require view';
'require form';
'require fs';
'require network';
'require poll';
'require ui';

const HELPER = '/usr/libexec/lan-bypass';

async function readStatus() {
	const result = await fs.exec(HELPER, ['status']);
	return JSON.parse(result.stdout);
}

function describeResult(status) {
	if (status.updating)
		return _('Updating…');
	if (!status.result)
		return _('No update since the last boot');
	return (status.result === 'ok' ? _('Succeeded') : _('Failed')) + ': ' + status.message;
}

function renderStatus(status) {
	const rows = [
		[_('State'), status.active ? _('Active') : _('Inactive')],
		[_('China ranges'), String(status.ranges)],
		[_('List updated'), status.updated
			? new Date(status.updated * 1000).toLocaleString()
			: _('Never, using the list shipped with the package')],
		[_('Last update result'), describeResult(status)],
		[_('Packets to China kept out of the proxy'), String(status.china_packets)],
		[_('Packets from bypassed devices'), String(status.source_packets)]
	];

	return E('table', { 'class': 'table' }, rows.map(([label, value]) =>
		E('tr', { 'class': 'tr' }, [
			E('td', { 'class': 'td left', 'width': '33%' }, label),
			E('td', { 'class': 'td left' }, value)
		])));
}

return view.extend({
	load() {
		return Promise.all([readStatus(), network.getHostHints()]);
	},

	async refresh() {
		const status = await readStatus();
		const container = document.getElementById('lan-bypass-status');
		if (container)
			container.replaceChildren(renderStatus(status));
	},

	async startUpdate() {
		const result = await fs.exec(HELPER, ['update-background']);
		if (result.code !== 0)
			ui.addNotification(null, E('p', _('Could not start the update: %s').format(result.stderr)), 'error');
		await this.refresh();
	},

	render([status, hosts]) {
		const map = new form.Map('lan-bypass', _('LAN Bypass'),
			_('Lets chosen traffic skip the transparent proxy in the firewall, before it reaches the proxy core.'));

		const overview = map.section(form.NamedSection, 'main', 'bypass', _('Status'));
		overview.render = () => E('div', { 'class': 'cbi-section' }, [
			E('h3', _('Status')),
			E('div', { 'id': 'lan-bypass-status' }, renderStatus(status)),
			E('button', {
				'class': 'btn cbi-button cbi-button-action',
				'click': ui.createHandlerFn(this, 'startUpdate')
			}, _('Update the China list now'))
		]);

		const settings = map.section(form.NamedSection, 'main', 'bypass', _('Settings'));

		settings.option(form.Flag, 'enabled', _('Enable'));

		const china = settings.option(form.Flag, 'china', _('Bypass mainland China'),
			_('Connections to mainland China addresses go straight out. The proxy cannot apply its rules to them, so block domestic ads in its DNS settings. The list is refreshed every day at 05:17.'));
		china.default = china.enabled;

		const source = settings.option(form.DynamicList, 'source', _('Bypassed devices'),
			_('All traffic from these addresses skips the proxy, DNS included. Add the NAS that runs the proxy nodes, otherwise its own connections loop back to it. Give each device a static lease first.'));
		source.datatype = 'or(ip4addr("nomask"),cidr4)';
		for (const [mac, name] of hosts.getMACHints()) {
			const address = hosts.getIPAddrByMACAddr(mac);
			if (address)
				source.value(address, '%s (%s)'.format(address, name || mac));
		}

		poll.add(() => this.refresh(), 5);
		return map.render();
	}
});
