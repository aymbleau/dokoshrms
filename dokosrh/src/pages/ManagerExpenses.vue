<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { Switch, createResource } from 'frappe-ui'

// API Manager : liste des Expense Claims de l'équipe du Manager
const managerClaims = createResource({
	url: 'hrms.api.get_manager_expense_claims',
	makeParams: (overrides) => ({
		for_approval: overrides?.for_approval ?? false,
		limit: overrides?.limit ?? 50,
	}),
	auto: false,
})

// Pour le détail d'un claim individuel
const claimLinesResource = createResource({
	url: 'hrms.api.expenses.get_expense_claim_lines',
	makeParams: ({ name }) => ({ name }),
	auto: false,
})

// État du composant
const loading = ref(true)
const error = ref(null)
const forApproval = ref(false)
const claimsList = ref([])
const isSubmitting = ref(false)

// La liste renvoie des objets plats ; le détail ne contient que les lignes.
// On garde les deux séparément et on les fusionne pour l'affichage.
const selectedName = ref(null)
const claimDetail = ref(null)

// Justificatif actuellement prévisualisé
const previewReceipt = ref(null)

const pageTitle = computed(() =>
	forApproval.value
		? __('Notes de frais en attente d\'approbation')
		: __('Notes de frais de l\'équipe'),
)

// Claims affichés dans la liste : pour l'onglet "À approuver" on filtre côté frontend
// car l'API renvoie déjà le bon filtre, mais pour l'onglet "Toutes" on montre tout sauf annulées.
const displayClaims = computed(() => {
	if (forApproval.value) {
		return claimsList.value
	}
	return claimsList.value.filter((c) => c.approval_status !== 'Cancelled')
})

// Vue unifiée de la note sélectionnée : les métadonnées viennent de la liste
// (employé, date, montant, devise, statut), les lignes du détail.
const claim = computed(() => {
	const item = claimsList.value.find((c) => c.name === selectedName.value)
	if (!item) return null
	return {
		...item,
		cost_center: claimDetail.value?.cost_center ?? null,
		expenses: claimDetail.value?.expenses ?? [],
	}
})

const claimLines = computed(() => claim.value?.expenses ?? [])
const receiptLines = computed(() => claimLines.value.filter((l) => l.receipt))

// canDecide : une claim est décisionnable si elle est en attente d'approbation
// Dans le backend, ce sont les claims avec docstatus=0 (Draft) et approval_status="Draft"
// L'API `for_approval=true` renvoie déjà ce filtre.
// Pour l'onglet "Toutes", on vérifie : approval_status === "Draft" && status === "Draft"
const canDecide = computed(() => {
	if (!claim.value) return false
	const c = claim.value
	return c.approval_status === 'Draft' && c.status === 'Draft'
})

const formatDate = (dateStr) => {
	if (!dateStr) return ''
	const date = new Date(dateStr)
	return date.toLocaleDateString()
}

const flt = (value) => {
	const number = Number(value)
	return Number.isFinite(number) ? number.toFixed(2) : '0.00'
}

const formatAmount = (value, currency) =>
	`${flt(value)}${currency ? ` ${currency}` : ''}`

// Badge theme selon approval_status
const approvalStatusTheme = (status) => {
	switch (status) {
		case 'Approved':
			return 'green'
		case 'Rejected':
			return 'red'
		case 'Cancelled':
			return 'gray'
		case 'Draft':
		default:
			return 'amber'
	}
}

// Label d'état composite pour l'affichage (status + approval_status)
const claimStateLabel = computed(() => {
	if (!claim.value) return ''
	const c = claim.value
	const ap = c.approval_status
	const st = c.status

	if (st === 'Cancelled' || ap === 'Cancelled') {
		return { label: __('Annulée'), theme: 'gray' }
	}
	if (ap === 'Rejected') {
		return { label: __('Rejetée'), theme: 'red' }
	}
	if (ap === 'Approved') {
		if (st === 'Paid') return { label: __('Payée'), theme: 'green' }
		if (st === 'Partially Paid')
			return { label: __('Partiellement remboursée'), theme: 'blue' }
		if (st === 'Unpaid') return { label: __('À rembourser'), theme: 'blue' }
		return { label: __('Approuvée'), theme: 'green' }
	}
	if (ap === 'Draft') {
		if (st === 'Submitted')
			return { label: __('Soumise · En attente'), theme: 'blue' }
		return { label: __('À approuver'), theme: 'amber' }
	}
	return { label: ap || st || '', theme: 'gray' }
})

// Expense.receipt est un champ Attach : on déduit le mode d'affichage de l'extension
const receiptKind = (url) => {
	const path = String(url || '').split('?')[0].split('#')[0]
	if (/\.pdf$/i.test(path)) return 'pdf'
	if (/\.(png|jpe?g|gif|webp|bmp|svg|avif|heic)$/i.test(path)) return 'image'
	return 'file'
}

const previewKind = computed(() => receiptKind(previewReceipt.value))

const previewFileName = computed(() => {
	const path = String(previewReceipt.value || '').split('?')[0].split('#')[0]
	return path.split('/').pop() || ''
})

const loadClaims = async () => {
	try {
		loading.value = true
		error.value = null

		const data = await managerClaims.fetch({
			for_approval: forApproval.value,
		})

		claimsList.value = data || []

		// Le filtre ou une décision peuvent avoir retiré la note sélectionnée :
		// on recale la sélection au lieu d'afficher un détail orphelin.
		const stillListed = claimsList.value.some(
			(c) => c.name === selectedName.value,
		)
		if (!stillListed) {
			await selectClaim(claimsList.value[0]?.name ?? null)
		}
	} catch (e) {
		error.value =
			e.message || __('Impossible de charger les notes de frais')
		console.error('ManagerExpenses fetch error:', e)
	} finally {
		loading.value = false
	}
}

onMounted(loadClaims)

// Le filtre est un booléen : on recharge la liste à chaque bascule.
watch(forApproval, loadClaims)

// Méthode pour sélectionner une note de frais et charger son détail
const selectClaim = async (claimName) => {
	if (!claimName) {
		selectedName.value = null
		claimDetail.value = null
		previewReceipt.value = null
		return
	}

	selectedName.value = claimName
	claimDetail.value = null
	previewReceipt.value = null

	try {
		error.value = null
		const detail = await claimLinesResource.fetch({ name: claimName })

		// L'utilisateur a pu changer de note pendant l'appel : on ignore
		// une réponse qui ne correspond plus à la sélection courante.
		if (selectedName.value !== claimName) return

		claimDetail.value = detail
		previewReceipt.value =
			detail?.expenses?.find((l) => l.receipt)?.receipt ?? null
	} catch (e) {
		if (selectedName.value !== claimName) return
		claimDetail.value = null
		previewReceipt.value = null
		error.value = e.message || __('Impossible de charger le détail')
	}
}

// Méthodes d'approbation/refus
const submitDecision = async (claimName, approve) => {
	try {
		isSubmitting.value = true
		error.value = null

		const endpoint = approve
			? 'hrms.api.approvals.approve_request'
			: 'hrms.api.approvals.reject_request'

		const result = await fetch(`/api/method/${endpoint}`, {
			method: 'POST',
			headers: {
				'Content-Type': 'application/json',
				'X-Frappe-CSRF-Token': window.csrf_token,
			},
			body: JSON.stringify({
				doctype: 'Expense Claim',
				name: claimName,
				approve,
			}),
			credentials: 'same-origin',
		})

		const data = await result.json()

		if (data.exc) {
			error.value =
				data.message ||
				(approve
					? __('Échec de l\'approbation')
					: __('Échec du refus'))
		} else {
			// loadClaims() recale la sélection si la note a quitté la liste.
			await loadClaims()
		}
	} catch (e) {
		error.value =
			e.message ||
			(approve
				? __('Erreur lors de l\'approbation')
				: __('Erreur lors du refus'))
	} finally {
		isSubmitting.value = false
	}
}

const approveClaim = (claimName) => submitDecision(claimName, true)
const rejectClaim = (claimName) => submitDecision(claimName, false)
</script>

<template>
	<BPage :loading="loading">
		<BHeader :title="pageTitle">
			<Switch
				v-model="forApproval"
				size="sm"
				:label="
					__('Afficher les notes de frais en attente d\'approbation')
				"
			/>
		</BHeader>

		<BAlert
			v-if="error"
			theme="red"
			variant="soft"
			icon="lucide-alert-triangle"
			class="flex items-center"
		>
			<p class="flex-1">{{ error }}</p>

			<BButton variant="ghost" theme="red" size="sm" @click="error = null">
				{{ __('Fermer') }}
			</BButton>
		</BAlert>

		<BDocumentWorkspace
			v-else
			rail-width="26rem"
			:pane-label="__('Justificatif')"
		>
			<template #header>
				<div class="flex items-baseline justify-between gap-2">
					<p class="font-medium text-ink-gray-9">
						{{ __('Notes de frais') }}
					</p>

					<p class="text-sm text-ink-gray-5">
						{{ __('{0} au total', [displayClaims.length]) }}
					</p>
				</div>
			</template>

			<!-- Rail : liste des notes de frais -->
			<template #default>
				<BEmptyList
					v-if="!displayClaims.length"
					icon="lucide-receipt-text"
					:title="
						forApproval
							? __('Aucune note en attente')
							: __('Aucune note de frais')
					"
					:description="
						__(
							'Les notes de frais de votre équipe apparaîtront ici.',
						)
					"
				/>

				<ul v-else class="flex flex-col gap-2">
					<li v-for="item in displayClaims" :key="item.name">
						<BButton
							theme="gray"
							:variant="
								selectedName === item.name ? 'soft' : 'outline'
							"
							class="w-full"
							:aria-current="
								selectedName === item.name ? 'true' : undefined
							"
							@click="selectClaim(item.name)"
						>
							<template #body>
								<div
									class="flex w-full flex-col items-start gap-1 text-left"
								>
									<div
										class="flex w-full items-baseline justify-between gap-2"
									>
										<span class="truncate font-semibold">
											{{ item.employee_name || item.employee }}
										</span>

										<BBadge
											:theme="approvalStatusTheme(item.approval_status)"
											variant="soft"
											size="sm"
											class="shrink-0"
										>
											{{
												item.approval_status ||
												__('Non initialisé')
											}}
										</BBadge>
									</div>

									<span class="w-full truncate text-sm text-ink-gray-6">
										{{ item.name }}
									</span>

									<div
										class="flex w-full items-baseline justify-between gap-2 text-sm"
									>
										<span class="text-ink-gray-7">
											{{ formatDate(item.posting_date) }}
										</span>

										<span class="font-medium tabular-nums">
											{{
												formatAmount(
													item.total_claimed_amount,
													item.currency,
												)
											}}
										</span>
									</div>
								</div>
							</template>
						</BButton>
					</li>
				</ul>
			</template>

			<!-- Pane : détail de la note sélectionnée + justificatif -->
			<template #pane>
				<div class="flex h-full min-h-0 flex-col">
					<BEmptyList
						v-if="!claim"
						icon="lucide-file-search"
						:title="__('Sélectionnez une note de frais')"
						:description="
							__(
								'Les informations, les dépenses et les justificatifs s\'afficheront ici.',
							)
						"
					/>

					<div
						v-else
						class="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-4"
					>
						<!-- Identité + État composite -->
						<div class="flex flex-wrap items-start justify-between gap-2">
							<div class="flex min-w-0 flex-col">
								<p class="truncate text-xl font-semibold">
									{{ claim.employee_name || claim.employee }}
								</p>

								<p class="truncate text-sm text-ink-gray-6">
									{{ claim.name }}
								</p>
							</div>

							<div class="flex items-center gap-2 shrink-0">
								<BBadge
									:theme="claimStateLabel.theme"
									variant="soft"
									size="lg"
								>
									{{ claimStateLabel.label }}
								</BBadge>

								<BBadge
									:theme="approvalStatusTheme(claim.approval_status)"
									variant="soft"
									size="sm"
								>
									{{
										claim.approval_status ||
										__('Non initialisé')
									}}
								</BBadge>
							</div>
						</div>

						<!-- Informations clés -->
						<dl class="grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-4">
							<div class="flex flex-col">
								<dt class="text-sm text-ink-gray-6">
									{{ __('Date') }}
								</dt>
								<dd class="font-medium">
									{{ formatDate(claim.posting_date) }}
								</dd>
							</div>

							<div class="flex flex-col">
								<dt class="text-sm text-ink-gray-6">
									{{ __('Montant') }}
								</dt>
								<dd class="font-medium tabular-nums">
									{{
										formatAmount(
											claim.total_claimed_amount,
											claim.currency,
										)
									}}
								</dd>
							</div>

							<div class="flex flex-col">
								<dt class="text-sm text-ink-gray-6">
									{{ __('Approbateur') }}
								</dt>
								<dd class="font-medium">
									{{
										claim.expense_approver ||
										__('Non défini')
									}}
								</dd>
							</div>

							<div class="flex flex-col">
								<dt class="text-sm text-ink-gray-6">
									{{ __('Centre de coûts') }}
								</dt>
								<dd class="font-medium">
									{{ claim.cost_center || __('Non défini') }}
								</dd>
							</div>
						</dl>

						<!-- Lignes de dépense -->
						<section class="flex flex-col gap-2">
							<h2 class="text-base font-semibold">
								{{ __('Dépenses ({0})', [claimLines.length]) }}
							</h2>

							<p
								v-if="!claimDetail"
								class="text-sm text-ink-gray-5"
							>
								{{ __('Chargement des dépenses…') }}
							</p>

							<p
								v-else-if="!claimLines.length"
								class="text-sm text-ink-gray-5"
							>
								{{ __('Aucune dépense sur cette note de frais.') }}
							</p>

							<ul v-else class="flex flex-col gap-2">
								<li
									v-for="line in claimLines"
									:key="line.name"
								>
									<BButton
										theme="gray"
										:variant="
											line.receipt &&
											previewReceipt === line.receipt
												? 'soft'
												: 'outline'
										"
										class="w-full"
										:disabled="!line.receipt"
										@click="previewReceipt = line.receipt"
									>
										<template #body>
											<div
												class="flex w-full flex-col items-start gap-1 text-left"
											>
												<div
													class="flex w-full items-baseline justify-between gap-2"
												>
													<span class="truncate font-medium">
														{{
															line.expense_type ||
															__('Type non précisé')
														}}
													</span>

													<span class="shrink-0 tabular-nums">
														{{
															formatAmount(
																line.amount,
																claim.currency,
															)
														}}
													</span>
												</div>

												<div
													class="flex w-full items-baseline justify-between gap-2 text-sm"
												>
													<span class="text-ink-gray-7">
														{{
															formatDate(
																line.expense_date,
															)
														}}
													</span>

													<span
														class="flex items-center gap-1 text-ink-gray-6"
													>
														<BIcon
															name="lucide-paperclip"
															class="size-3"
														/>
														{{
															line.receipt
																? __('Voir le justificatif')
																: __('Aucun justificatif')
														}}
													</span>
												</div>
											</div>
										</template>
									</BButton>
								</li>
							</ul>
						</section>

						<!-- Justificatif -->
						<section class="flex flex-col gap-2">
							<h2 class="text-base font-semibold">
								{{ __('Justificatif') }}
							</h2>

							<!-- Plusieurs pièces : un sélecteur par ligne -->
							<div
								v-if="receiptLines.length > 1"
								class="flex flex-wrap gap-2"
							>
								<BButton
									v-for="line in receiptLines"
									:key="line.name"
									size="sm"
									theme="gray"
									:variant="
										previewReceipt === line.receipt
											? 'soft'
											: 'outline'
									"
									@click="previewReceipt = line.receipt"
								>
									{{
										line.expense_type ||
										__('Dépense')
									}}
								</BButton>
							</div>

							<!-- Aucun justificatif -->
							<BEmptyList
								v-if="!receiptLines.length"
								icon="lucide-paperclip"
								:title="__('Aucun justificatif')"
								:description="
									__(
										'Cette note de frais ne comporte aucune pièce jointe.',
									)
								"
							/>

							<!-- Image -->
							<img
								v-else-if="previewKind === 'image'"
								:src="previewReceipt"
								:alt="previewFileName"
								class="max-h-[60vh] w-full rounded border border-outline-gray-2 object-contain"
							/>

							<!-- PDF -->
							<iframe
								v-else-if="previewKind === 'pdf'"
								:src="previewReceipt"
								:title="previewFileName"
								class="h-[60vh] w-full rounded border border-outline-gray-2"
							></iframe>

							<!-- Format non affichable : lien vers le fichier -->
							<div
								v-else
								class="flex flex-col items-start gap-3"
							>
								<BEmptyList
									icon="lucide-file"
									:title="__('Aperçu non disponible')"
									:description="
										__(
											'Ce format ne peut pas être prévisualisé ici.',
										)
									"
								/>

								<BButton
									:href="previewReceipt"
									variant="outline"
									leading-icon="lucide-external-link"
								>
									{{ __('Ouvrir le justificatif') }}
								</BButton>
							</div>
						</section>

						<!-- Décision -->
						<div
							class="flex flex-wrap items-center justify-end gap-2 border-t border-outline-gray-2 pt-3"
						>
							<template v-if="canDecide">
								<BButton
									variant="outline"
									theme="red"
									:disabled="isSubmitting"
									@click="rejectClaim(claim.name)"
								>
									{{ __('Refuser') }}
								</BButton>

								<BButton
									variant="solid"
									theme="primary"
									:loading="isSubmitting"
									@click="approveClaim(claim.name)"
								>
									{{ __('Approuver') }}
								</BButton>
							</template>

							<p v-else class="text-sm text-ink-gray-6">
								{{
									__(
										'Cette note de frais n\'est pas en attente de décision.',
									)
								}}
							</p>
						</div>
					</div>
				</div>
			</template>
		</BDocumentWorkspace>
	</BPage>
</template>