#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CENTRO POKÉMON - Trabalho de Python (apenas biblioteca padrão, nada para instalar)

Rodar:                          python centro_pokemon.py
Ensaio com esperas curtas:      python centro_pokemon.py --rapido
Demonstração automática:        python centro_pokemon.py --demo
Nova senha da enfermeira:       python centro_pokemon.py --senha-enfermeira
Ativar 2FA da enfermeira:       python centro_pokemon.py --ativar-2fa
Autorizar mudança nos dados:    python centro_pokemon.py --atualizar-integridade
Testes automáticos:             python -m unittest -v

Módulos (devem ficar na mesma pasta):
  centro_pokemon.py  menus, login e sessões (este arquivo)
  dados.py           importação dos txt, configuração, treinadores e registros
  seguranca.py       criptografia, senhas, bloqueio, auditoria, 2FA, integridade
  interface.py       tela, cores, animações e leitura de entradas
  jogo.py            equipe, Pokédex, batalha, captura e Centro Pokémon
  algoritmos.py      ordenação (insertion sort) e busca binária
  som.py             canto da Chansey (gera e toca um arquivo WAV)
  demo.py            modo de demonstração

Arquivos de dados: pokemon_gen1.txt, tipos.txt, pocoes.txt, config.txt, enfermeira.txt e
treinadores.txt. Os demais (historico, batalhas, auditoria, bloqueios, integridade, chave) são criados
sozinhos.

CONTAS DE DEMONSTRAÇÃO (apague do projeto real):
  Enfermeira Joy -> senha: Chansey#113
  Treinador ash   -> senha: Pikachu#025
  Treinador misty -> senha: Staryu#120
  Treinador brock -> senha: Onix#095
"""
import sys
import time

import algoritmos
import dados
import interface as ui
import jogo
import seguranca


# ------------------------------------------------ SESSÃO DO TREINADOR
class Sessao:
    """Estado de um treinador logado: usuário, chave dos dados (DEK), campos criptografados e perfil."""

    def __init__(self, usuario, dek, campos, perfil):
        self.usuario, self.dek, self.campos, self.perfil = usuario, dek, campos, perfil

    def salvar(self):
        """Recifra o perfil com a DEK (a senha não é necessária) e regrava o treinadores.txt."""
        self.campos = seguranca.salvar_dados(self.campos, self.dek, self.perfil)
        tabela = dados.carregar_treinadores()
        tabela[self.usuario] = self.campos
        dados.salvar_treinadores(tabela)


def falha_login(chave, quem):
    """Tudo o que acontece depois de um login errado: conta a falha, registra na auditoria,
    espera 1 s (dificulta força bruta) e avisa o usuário."""
    restantes = seguranca.registrar_falha(chave)
    seguranca.auditar("LOGIN_FALHA", quem)
    time.sleep(1)
    if restantes <= 0:
        ui.aviso(f"Muitas tentativas. Acesso bloqueado por {dados.CFG['BLOQUEIO_SEG']}s.", 2.5)
    else:
        ui.aviso(f"Credenciais incorretas. Tentativas restantes: {restantes}", 2.2)


def mostrar_codigo(codigo, motivo):
    """Mostra o código de recuperação UMA única vez."""
    ui.tela("CÓDIGO DE RECUPERAÇÃO")
    print(motivo + "\n")
    print("   " + ui.cor("amarelo", codigo) + "\n")
    print("Anote em lugar seguro. Ele permite recuperar a conta se você esquecer a senha")
    print("e não será mostrado de novo. Quem tiver o código consegue redefinir a senha.")
    ui.pausar()


def pedir_nova_senha(usuario):
    """Pede a nova senha duas vezes e aplica a política de senha forte. Devolve a senha ou None."""
    print("Senha: mínimo 8 caracteres, com maiúscula, minúscula, número e símbolo.")
    senha = ui.ler_senha("Nova senha: ")
    erro = seguranca.validar_senha(senha, usuario)
    if erro:
        ui.aviso(f"Senha fraca: {erro}.", 2.5)
        return None
    if senha != ui.ler_senha("Repita a nova senha: "):
        ui.aviso("A confirmação não confere.")
        return None
    return senha


def trocar_senha(sessao):
    """Exige a senha atual (erro conta como tentativa), aplica a política e re-embrulha só a DEK."""
    ui.tela("TROCAR SENHA")
    if not seguranca.verificar_senha_conta(sessao.campos, ui.ler_senha("Senha atual: ")):
        seguranca.auditar("TROCA_SENHA_FALHA", sessao.usuario)
        seguranca.registrar_falha(sessao.usuario)
        return ui.aviso("Senha atual incorreta.")
    nova = pedir_nova_senha(sessao.usuario)
    if nova is None:
        return
    sessao.campos = seguranca.trocar_senha_conta(sessao.campos, sessao.dek, nova)
    sessao.salvar()
    seguranca.auditar("SENHA_ALTERADA", sessao.usuario)
    ui.aviso("Senha alterada! Seus dados continuam protegidos.")


def novo_codigo(sessao):
    """Gera outro código de recuperação (o anterior deixa de valer). Pede a senha para confirmar."""
    ui.tela("NOVO CÓDIGO DE RECUPERAÇÃO")
    if input("O código anterior deixará de funcionar. Continuar? (s/n): ").strip().lower() != "s":
        return
    if not seguranca.verificar_senha_conta(sessao.campos, ui.ler_senha("Confirme sua senha: ")):
        seguranca.auditar("CODIGO_RECUPERACAO_FALHA", sessao.usuario)
        return ui.aviso("Senha incorreta.")
    sessao.campos, codigo = seguranca.regenerar_recuperacao(sessao.campos, sessao.dek)
    sessao.salvar()
    seguranca.auditar("CODIGO_RECUPERACAO_NOVO", sessao.usuario)
    mostrar_codigo(codigo, "Novo código gerado!")


def menu_conta(sessao):
    while True:
        ui.tela("CONTA E SEGURANÇA")
        print("1) Trocar senha\n2) Gerar novo código de recuperação\n0) Voltar")
        op = ui.ler_menu()
        if op == "1":
            trocar_senha(sessao)
        elif op == "2":
            novo_codigo(sessao)
        elif op == "0":
            return
        else:
            ui.aviso("Opção inválida.")


def sessao_treinador(sessao):
    """Menu principal do treinador. Cada opção abre uma tela própria (tela limpa) e, depois de qualquer
    ação, os dados são salvos já criptografados. Sai ao escolher 0 ou por inatividade."""
    perfil = sessao.perfil
    equipe = perfil["equipe"]
    try:
        while True:
            ui.tela(f"TREINADOR: {perfil['nome'].upper()}")
            print("1) Ver equipe\n2) Adicionar Pokémon\n3) Ordenar equipe\n4) Pokédex\n"
                  "5) Batalhar\n6) Ir ao Centro Pokémon\n7) Conta e segurança\n0) Salvar e sair")
            op = ui.ler_menu()
            if op == "1":
                ui.tela("SUA EQUIPE")
                jogo.mostrar_equipe(equipe)
                ui.pausar()
            elif op == "2":
                jogo.adicionar_pokemon(equipe)
                ui.pausar()
            elif op == "3":
                jogo.menu_ordenar(equipe)
                ui.pausar()
            elif op == "4":
                jogo.menu_pokedex()
            elif op == "5":
                jogo.batalhar(sessao.usuario, perfil)
                ui.pausar()
            elif op == "6":
                jogo.visita_centro(sessao.usuario, perfil)
                ui.pausar()
            elif op == "7":
                menu_conta(sessao)
            elif op == "0":
                break
            else:
                ui.aviso("Opção inválida.")
                continue
            sessao.salvar()                     # salva automaticamente depois de cada ação
    except ui.SessaoExpirada:                   # mais de INATIVIDADE_MAX sem digitar
        seguranca.auditar("SESSAO_EXPIRADA", sessao.usuario)
        ui.aviso("Sessão encerrada por inatividade.", 2.5)
    sessao.salvar()                             # salva uma última vez ao sair
    seguranca.auditar("LOGOUT", sessao.usuario)
    ui.aviso("Dados salvos com criptografia. Até a próxima!")


# ------------------------------------------------ CADASTRO, LOGIN E RECUPERAÇÃO
def criar_treinador():
    """Cadastro: valida usuário e senha, cria o treinador sem Pokémon e com o inventário inicial de
    poções, grava criptografado, mostra o código de recuperação e já entra na sessão."""
    ui.tela("CRIAR NOVO TREINADOR")
    usuario = input("Usuário (3-20 letras, números ou _): ").strip().lower()
    if not seguranca.usuario_valido(usuario) or usuario in dados.carregar_treinadores():
        return ui.aviso("Usuário inválido ou já existente.", 2.5)
    senha = pedir_nova_senha(usuario)
    if senha is None:
        return
    nome = input("Nome do treinador: ").strip()[:20] or usuario.title()   # se vier vazio, usa o usuário
    perfil = {"nome": nome, "equipe": [], "pocoes": dict(dados.POCOES_INICIAIS)}
    campos, codigo, dek = seguranca.criar_conta(senha, perfil)
    tabela = dados.carregar_treinadores()
    tabela[usuario] = campos
    dados.salvar_treinadores(tabela)
    seguranca.auditar("CONTA_CRIADA", usuario)
    mostrar_codigo(codigo, "Conta criada com sucesso!")
    sessao_treinador(Sessao(usuario, dek, campos, perfil))


def entrar_treinador():
    """Login com várias proteções: bloqueio temporário após erros, senha sem eco, mesma mensagem para
    'usuário não existe' e 'senha errada' e tempo parecido nos dois casos (não revela quem existe).
    Contas antigas são migradas para o formato novo no primeiro login."""
    ui.tela("LOGIN DE TREINADOR")
    usuario = input("Usuário: ").strip().lower()
    if not seguranca.usuario_valido(usuario):
        return ui.aviso("Credenciais incorretas.")
    restante = seguranca.segundos_bloqueado(usuario)          # conta bloqueada? nem pede a senha
    if restante:
        return ui.aviso(f"Conta bloqueada por excesso de tentativas. Aguarde {restante}s.", 2.5)
    senha = ui.ler_senha("Senha: ")
    campos = dados.carregar_treinadores().get(usuario)
    sessao, codigo_novo = None, None
    try:
        if campos is None:
            seguranca.gasto_falso(senha)                      # gasta o mesmo tempo de um login real
        elif campos[0] == "v3":
            aberto = seguranca.abrir_conta(campos, senha)     # a senha É a chave da DEK
            if aberto:
                sessao = Sessao(usuario, aberto[0], campos, aberto[1])
        else:                                                 # formato antigo: abre e migra
            migrado = seguranca.migrar_legado(campos[0], senha)
            if migrado:
                perfil, campos, codigo_novo, dek = migrado
                sessao = Sessao(usuario, dek, campos, perfil)
    except seguranca.DadosCorrompidos:
        seguranca.auditar("DADOS_CORROMPIDOS", usuario)
        return ui.aviso("Senha correta, mas os dados da conta foram corrompidos ou adulterados.\n"
                        "Procure um backup na pasta backups/.", 4)
    if sessao is None:
        return falha_login(usuario, usuario)
    seguranca.limpar_falhas(usuario)
    seguranca.auditar("LOGIN_OK", usuario)
    dados.fazer_backup()                                      # backup ANTES de qualquer gravação da sessão
    jogo.migrar_equipe(sessao.perfil["equipe"])               # contas antigas: HP máximo oficial
    if codigo_novo:
        sessao.salvar()
        seguranca.auditar("CONTA_MIGRADA", usuario)
        mostrar_codigo(codigo_novo, "Sua conta foi atualizada para a criptografia nova (scrypt + envelope).")
    sessao_treinador(sessao)


def recuperar_senha():
    """Esqueci a senha: o código de recuperação abre a chave dos dados, define-se uma nova senha e um
    NOVO código é gerado (o antigo vale uma vez só). Erros contam como tentativas, como no login."""
    ui.tela("ESQUECI MINHA SENHA")
    usuario = input("Usuário: ").strip().lower()
    if not seguranca.usuario_valido(usuario):
        return ui.aviso("Credenciais incorretas.")
    chave = "rec:" + usuario
    restante = seguranca.segundos_bloqueado(chave)
    if restante:
        return ui.aviso(f"Recuperação bloqueada por excesso de tentativas. Aguarde {restante}s.", 2.5)
    codigo = ui.ler_senha("Código de recuperação (XXXX-XXXX-XXXX-XXXX): ")
    campos = dados.carregar_treinadores().get(usuario)
    dek = seguranca.abrir_com_codigo(campos, codigo) if campos else None
    if dek is None:
        seguranca.gasto_falso(codigo)
        return falha_login(chave, usuario)
    nova = pedir_nova_senha(usuario)
    if nova is None:
        return
    campos = seguranca.trocar_senha_conta(campos, dek, nova)
    campos, codigo_novo = seguranca.regenerar_recuperacao(campos, dek)
    tabela = dados.carregar_treinadores()
    tabela[usuario] = campos
    dados.salvar_treinadores(tabela)
    seguranca.limpar_falhas(chave)
    seguranca.limpar_falhas(usuario)                          # quem recuperou a conta também a desbloqueia
    seguranca.auditar("SENHA_RECUPERADA", usuario)
    mostrar_codigo(codigo_novo, "Senha redefinida! O código antigo foi invalidado. Guarde este novo:")


# ------------------------------------------------ ENFERMEIRA
def autenticar_enfermeira(com_tela=True):
    """Senha + código de 6 dígitos (se o 2FA estiver ativo), com bloqueio após erros. A chave
    '@enfermeira' não colide com treinadores porque '@' não é permitido nos nomes. Devolve a senha
    digitada se autenticou (para os comandos que precisam dela) ou None."""
    if com_tela:
        ui.tela("LOGIN DA ENFERMEIRA")
    chave = "@enfermeira"
    restante = seguranca.segundos_bloqueado(chave)
    if restante:
        ui.aviso(f"Acesso bloqueado por excesso de tentativas. Aguarde {restante}s.", 2.5)
        return None
    senha = ui.ler_senha("Senha da Enfermeira Joy: ")
    if not seguranca.verificar_senha_enfermeira(senha):
        falha_login(chave, "enfermeira")
        return None
    if seguranca.tem_2fa():
        segredo = seguranca.segredo_2fa(senha)
        codigo = input("Código de 6 dígitos do autenticador: ").strip()
        if not segredo or not seguranca.verificar_totp(segredo, codigo):
            falha_login(chave, "enfermeira (2FA)")
            return None
    seguranca.atualizar_hash_se_legado(senha)                # hash antigo (PBKDF2) -> scrypt
    seguranca.limpar_falhas(chave)
    seguranca.auditar("LOGIN_OK", "enfermeira", "senha + 2FA" if seguranca.tem_2fa() else "senha")
    return senha


def menu_enfermeira():
    """Área da enfermeira (controle de acesso): vê histórico, batalhas, nomes dos treinadores e a
    auditoria, mas nunca os dados dos treinadores, que só abrem com a senha de cada um."""
    try:
        while True:
            ui.tela("ENFERMEIRA JOY")
            print("1) Histórico de atendimentos\n2) Buscar atendimentos por treinador\n"
                  "3) Treinadores cadastrados\n4) Histórico de batalhas\n"
                  "5) Auditoria de segurança (últimos registros)\n"
                  "6) Verificar integridade (auditoria e arquivos de dados)\n0) Sair")
            op = ui.ler_menu()
            if op in ("1", "2"):
                ui.tela("HISTÓRICO DE ATENDIMENTOS")
                filtro = input("Nome do treinador: ").strip() if op == "2" else ""
                linhas = dados.ler_registros(dados.F_HISTORICO, filtro)
                print()
                for data, quem, qtd, pocoes, seg in linhas:
                    print(f"  {data} | {quem:<10} | {qtd} Pokémon | {pocoes} poção(ões) | {seg}s")
                print("Nenhum registro." if not linhas else "")
                ui.pausar()
            elif op == "3":
                ui.tela("TREINADORES CADASTRADOS")
                print("(Os dados são criptografados: a enfermeira só vê os nomes.)\n")
                for u in algoritmos.ordenar(list(dados.carregar_treinadores()), lambda x: x):
                    print("  -", u)
                ui.pausar()
            elif op == "4":
                ui.tela("HISTÓRICO DE BATALHAS")
                linhas = dados.ler_registros(dados.F_BATALHAS)[-15:]       # as 15 mais recentes
                print()
                for data, quem, meu, adv, res, perdido, cap in linhas:
                    print(f"  {data} | {quem:<10} | {meu} x {adv} | {res} | -{perdido} HP | capturou: {cap}")
                print("Nenhuma batalha registrada." if not linhas else "")
                ui.pausar()
            elif op == "5":
                ui.tela("AUDITORIA DE SEGURANÇA")
                linhas = dados.ler_registros(dados.F_AUDITORIA)[-15:]      # os 15 mais recentes
                print()
                for data, evento, quem, detalhe, _selo in linhas:
                    print(f"  {data} | {evento:<22} | {quem:<12} | {detalhe}")
                print("Nenhum registro." if not linhas else "")
                ui.pausar()
            elif op == "6":
                ui.tela("VERIFICAÇÃO DE INTEGRIDADE")
                ok, linha, total = seguranca.verificar_auditoria()
                print()
                if ok:
                    print(ui.cor("verde", f"Auditoria OK: {total} registros, corrente de HMAC íntegra."))
                else:
                    print(ui.cor("vermelho", f"ALERTA: o registro da linha {linha} da auditoria foi adulterado!"))
                alterados = seguranca.verificar_manifesto()
                if alterados:
                    print(ui.cor("vermelho", "ALERTA: arquivos de dados alterados: " + ", ".join(alterados)))
                else:
                    print(ui.cor("verde", "Arquivos de dados OK: pokemon_gen1, tipos, pocoes e config íntegros."))
                seguranca.auditar("VERIFICACAO_INTEGRIDADE", "enfermeira",
                                  "ok" if ok and not alterados else "ALERTA")
                ui.pausar()
            elif op == "0":
                seguranca.auditar("LOGOUT", "enfermeira")
                return
            else:
                ui.aviso("Opção inválida.")
    except ui.SessaoExpirada:
        seguranca.auditar("SESSAO_EXPIRADA", "enfermeira")
        ui.aviso("Sessão encerrada por inatividade.", 2.5)


# ------------------------------------------------ COMANDOS ESPECIAIS (linha de comando)
def cli_senha_enfermeira():
    """Cria/troca o enfermeira.txt (só salt + hash). Se já existir senha, exige a atual primeiro."""
    if seguranca.ler_enfermeira() is not None:
        print("Já existe uma senha de enfermeira. Confirme a atual para trocá-la.")
        if not autenticar_enfermeira(com_tela=False):
            sys.exit("Autenticação falhou.")
    print("Definir a senha da Enfermeira Joy (gera o enfermeira.txt)")
    print("Mínimo 8 caracteres, com maiúscula, minúscula, número e símbolo.")
    nova = ui.ler_senha("Nova senha: ")
    erro = seguranca.validar_senha(nova, "joy")
    if erro:
        sys.exit(f"Senha fraca: {erro}.")
    if nova != ui.ler_senha("Repita a senha: "):
        sys.exit("A confirmação não confere.")
    seguranca.definir_senha_enfermeira(nova)
    seguranca.auditar("SENHA_ENFERMEIRA_DEFINIDA", "enfermeira")
    print("enfermeira.txt gerado. (O 2FA fica desligado: use --ativar-2fa para ligar.)")


def cli_ativar_2fa():
    """Gera um segredo TOTP, mostra para o app autenticador e só ativa se o primeiro código conferir."""
    senha = autenticar_enfermeira(com_tela=False)
    if not senha:
        sys.exit("Autenticação falhou.")
    segredo = seguranca.gerar_segredo_totp()
    print("\nNo app autenticador (Google Authenticator, Authy, Microsoft Authenticator...),")
    print("escolha 'inserir chave de configuração' e digite:\n")
    print("   Chave: " + segredo)
    print("   (ou use o endereço: " + seguranca.uri_totp(segredo) + ")\n")
    codigo = input("Digite o código de 6 dígitos que o app mostra agora: ").strip()
    if not seguranca.verificar_totp(segredo, codigo):
        sys.exit("Código incorreto. O 2FA NÃO foi ativado.")
    seguranca.ativar_2fa(senha, segredo)
    seguranca.auditar("2FA_ATIVADO", "enfermeira")
    print("2FA ativado! Nos próximos logins da enfermeira será pedido o código do app.")


def cli_atualizar_integridade():
    """Depois de uma mudança legítima nos arquivos de dados, só a enfermeira autentica e regrava os selos."""
    if not autenticar_enfermeira(com_tela=False):
        sys.exit("Autenticação falhou.")
    seguranca.gerar_manifesto()
    seguranca.auditar("INTEGRIDADE_ATUALIZADA", "enfermeira")
    print("Selos de integridade atualizados para os arquivos de dados atuais.")


def preparar_seguranca(verificar=True):
    """Primeiros passos de segurança a cada execução: migra a auditoria antiga (se houver), garante a
    chave e, se 'verificar', confere os selos dos arquivos de dados (falha fechada: se algo mudou, não abre)."""
    migrou = seguranca.migrar_auditoria_legada()
    seguranca.chave_auditoria()                       # cria a chave na 1ª execução
    if migrou:
        seguranca.auditar("MIGRACAO_AUDITORIA", "sistema", "corrente antiga arquivada")
    if not verificar:
        return
    resultado = seguranca.verificar_manifesto()
    if resultado is None:                             # 1ª execução: os selos foram criados agora
        seguranca.auditar("INTEGRIDADE_CRIADA", "sistema", "selos dos arquivos de dados")
    elif resultado:
        seguranca.auditar("INTEGRIDADE_FALHA", "sistema", ",".join(resultado))
        sys.exit("ALERTA DE SEGURANÇA: arquivo(s) de dados alterado(s): " + ", ".join(resultado) + "\n"
                 "Se a mudança foi legítima, a enfermeira autoriza com:\n"
                 "    python centro_pokemon.py --atualizar-integridade\n"
                 "Caso contrário, restaure o arquivo original.")


def comando_especial(args):
    """Executa um comando de linha de comando (se houver). Devolve True se executou algum."""
    if "--demo" in args:                              # demonstração automática (usa dados temporários)
        import demo
        demo.executar()
        return True
    dados.garantir_arquivos()
    if "--senha-enfermeira" in args:                  # estes comandos funcionam mesmo com dados alterados
        preparar_seguranca(verificar=False)
        cli_senha_enfermeira()
        return True
    if seguranca.ler_enfermeira() is None:
        sys.exit("enfermeira.txt ausente, vazio ou em formato inválido.\n"
                 "Restaure o arquivo original do projeto ou gere um novo com:\n"
                 "    python centro_pokemon.py --senha-enfermeira")
    if "--ativar-2fa" in args:
        preparar_seguranca(verificar=False)
        cli_ativar_2fa()
        return True
    if "--atualizar-integridade" in args:
        preparar_seguranca(verificar=False)
        cli_atualizar_integridade()
        return True
    return False


def main():
    try:
        if comando_especial(sys.argv[1:]):
            return
    except (KeyboardInterrupt, EOFError):             # Ctrl+C ou entrada encerrada no meio do comando
        sys.exit("\nOperação cancelada.")
    preparar_seguranca()
    dados.carregar_tudo()                             # importa pokemon_gen1, tipos, pocoes e config
    # lista de nomes ordenada: necessária para a busca binária funcionar
    dados.NOMES_ORDENADOS[:] = algoritmos.ordenar(list(dados.POKEDEX), lambda n: n)
    try:                                              # Ctrl+C ou fim da entrada encerram sem mostrar erro
        while True:
            ui.tela("CENTRO POKÉMON - LOGIN")
            print("1) Enfermeira Joy\n2) Criar novo treinador\n"
                  "3) Entrar como treinador (Ash, Misty, Brock ou o seu)\n"
                  "4) Esqueci minha senha (código de recuperação)\n0) Sair")
            print("\nContas de demonstração e senhas: veja o LEIAME.txt")
            op = ui.ler_menu(expira=False)
            if op == "1":
                if autenticar_enfermeira():
                    menu_enfermeira()
            elif op == "2":
                criar_treinador()
            elif op == "3":
                entrar_treinador()
            elif op == "4":
                recuperar_senha()
            elif op == "0":
                break
            else:
                ui.aviso("Opção inválida.")
    except (KeyboardInterrupt, EOFError):
        pass
    ui.limpar()
    print("Obrigado por visitar o Centro Pokémon!")


# Só roda main() quando o arquivo é executado diretamente (e não quando é importado por outro programa)
if __name__ == "__main__":
    main()
