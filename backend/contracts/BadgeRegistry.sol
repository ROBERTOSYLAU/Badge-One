// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @title BadgeRegistry
 * @dev Smart Contract para registro de credenciais digitais no Polygon
 * Badge One - Autoridade Nacional de Validação Digital
 */
contract BadgeRegistry {
    
    // Estrutura de um Badge
    struct BadgeRecord {
        bytes32 badgeHash;
        address issuer;
        uint256 issuedAt;
        bool isActive;
        string metadataURI;  // IPFS URI
    }
    
    // Mapping de hash do badge para o registro
    mapping(bytes32 => BadgeRecord) public badges;
    
    // Mapping de organização para seus badges
    mapping(address => bytes32[]) public organizationBadges;
    
    // Mapping para verificar se um badge já existe
    mapping(bytes32 => bool) public badgeExists;
    
    // Contador total de badges
    uint256 public totalBadges;
    
    // Owner do contrato
    address public owner;
    
    // Organizações autorizadas
    mapping(address => bool) public authorizedOrganizations;
    
    // Eventos
    event BadgeRegistered(
        bytes32 indexed badgeHash,
        address indexed issuer,
        string metadataURI,
        uint256 timestamp
    );
    
    event BadgeRevoked(
        bytes32 indexed badgeHash,
        address indexed revokedBy,
        uint256 timestamp
    );
    
    event OrganizationAuthorized(
        address indexed organization,
        uint256 timestamp
    );
    
    event OrganizationRevoked(
        address indexed organization,
        uint256 timestamp
    );
    
    // Modificadores
    modifier onlyOwner() {
        require(msg.sender == owner, "Apenas o proprietario pode executar");
        _;
    }
    
    modifier onlyAuthorized() {
        require(
            authorizedOrganizations[msg.sender] || msg.sender == owner,
            "Organizacao nao autorizada"
        );
        _;
    }
    
    constructor() {
        owner = msg.sender;
        authorizedOrganizations[msg.sender] = true;
    }
    
    /**
     * @dev Registra um novo badge no blockchain
     * @param _badgeHash Hash SHA256 do badge
     * @param _metadataURI URI do IPFS com metadados
     */
    function registerBadge(
        bytes32 _badgeHash,
        string memory _metadataURI
    ) public onlyAuthorized {
        require(_badgeHash != bytes32(0), "Hash invalido");
        require(!badgeExists[_badgeHash], "Badge ja registrado");
        require(bytes(_metadataURI).length > 0, "Metadata URI vazio");
        
        BadgeRecord memory newBadge = BadgeRecord({
            badgeHash: _badgeHash,
            issuer: msg.sender,
            issuedAt: block.timestamp,
            isActive: true,
            metadataURI: _metadataURI
        });
        
        badges[_badgeHash] = newBadge;
        badgeExists[_badgeHash] = true;
        organizationBadges[msg.sender].push(_badgeHash);
        totalBadges++;
        
        emit BadgeRegistered(_badgeHash, msg.sender, _metadataURI, block.timestamp);
    }
    
    /**
     * @dev Verifica se um badge é válido e ativo
     * @param _badgeHash Hash do badge para verificar
     */
    function verifyBadge(bytes32 _badgeHash) public view returns (
        bool exists,
        bool isActive,
        address issuer,
        uint256 issuedAt,
        string memory metadataURI
    ) {
        if (!badgeExists[_badgeHash]) {
            return (false, false, address(0), 0, "");
        }
        
        BadgeRecord memory badge = badges[_badgeHash];
        return (
            true,
            badge.isActive,
            badge.issuer,
            badge.issuedAt,
            badge.metadataURI
        );
    }
    
    /**
     * @dev Revoga um badge (apenas pelo emissor ou owner)
     * @param _badgeHash Hash do badge para revogar
     */
    function revokeBadge(bytes32 _badgeHash) public {
        require(badgeExists[_badgeHash], "Badge nao encontrado");
        
        BadgeRecord storage badge = badges[_badgeHash];
        require(
            badge.issuer == msg.sender || msg.sender == owner,
            "Apenas emissor ou owner pode revogar"
        );
        require(badge.isActive, "Badge ja revogado");
        
        badge.isActive = false;
        
        emit BadgeRevoked(_badgeHash, msg.sender, block.timestamp);
    }
    
    /**
     * @dev Autoriza uma organização a emitir badges
     * @param _organization Endereço da organização
     */
    function authorizeOrganization(address _organization) public onlyOwner {
        require(_organization != address(0), "Endereco invalido");
        require(!authorizedOrganizations[_organization], "Ja autorizada");
        
        authorizedOrganizations[_organization] = true;
        
        emit OrganizationAuthorized(_organization, block.timestamp);
    }
    
    /**
     * @dev Remove autorização de uma organização
     * @param _organization Endereço da organização
     */
    function revokeOrganization(address _organization) public onlyOwner {
        require(authorizedOrganizations[_organization], "Nao autorizada");
        
        authorizedOrganizations[_organization] = false;
        
        emit OrganizationRevoked(_organization, block.timestamp);
    }
    
    /**
     * @dev Retorna todos os badges de uma organização
     * @param _organization Endereço da organização
     */
    function getOrganizationBadges(address _organization) 
        public 
        view 
        returns (bytes32[] memory) 
    {
        return organizationBadges[_organization];
    }
    
    /**
     * @dev Verifica se uma organização está autorizada
     * @param _organization Endereço da organização
     */
    function isOrganizationAuthorized(address _organization) 
        public 
        view 
        returns (bool) 
    {
        return authorizedOrganizations[_organization];
    }
    
    /**
     * @dev Retorna informações completas de um badge
     * @param _badgeHash Hash do badge
     */
    function getBadgeInfo(bytes32 _badgeHash) 
        public 
        view 
        returns (BadgeRecord memory) 
    {
        require(badgeExists[_badgeHash], "Badge nao encontrado");
        return badges[_badgeHash];
    }
}
